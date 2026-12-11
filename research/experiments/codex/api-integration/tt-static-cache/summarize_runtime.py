"""Validate the crossover and compare elapsed time on each physical core."""

from collections import Counter
import itertools
import json
from pathlib import Path
from statistics import geometric_mean, median
import sys

from runtime import ARMS, CPUS, STAGES, DIAGNOSTICS, load_plan, read


def records(path):
    header, *rows = map(json.loads, path.read_bytes().splitlines())
    return header, rows


def ident(row):
    return tuple(row[key] for key in ("opening", "role", "ply", "regime"))


def index(rows):
    by_case = {ident(row): row for row in rows}
    assert len(by_case) == len(rows)
    return by_case


def stable(search):
    return {key: value for key, value in search.items() if key not in ("counts", "elapsed_ns", "cpu_ns")}


def verify(plan, plan_sha, directory):
    assert tuple(plan["cpus"]) == CPUS and tuple(plan["arms"]) == ARMS and tuple(plan["depths"]) == STAGES
    assert len(plan["waves"]) == 3 and all(Counter(wave.values()) == dict.fromkeys(ARMS, 2) for wave in plan["waves"])
    schedules = {tuple(wave[str(cpu)] for wave in plan["waves"]) for cpu in CPUS}
    assert schedules == set(itertools.permutations(ARMS))
    previous = DIAGNOSTICS / "raw"
    expected = {(arm, depth): index(records(previous / f"{arm}-d{depth}.jsonl")[1])
                for arm in ("exact_tag", "untagged") for depth in STAGES}
    result, order = {}, {}
    for wave, assignments in enumerate(plan["waves"]):
        for cpu in CPUS:
            arm = assignments[str(cpu)]
            header, rows = records(directory / f"wave{wave}/cpu{cpu}.jsonl")
            assert (header["arm"], header["wave"], header["cpu"], header["plan_sha256"]) == (arm, wave, cpu, plan_sha)
            for depth in STAGES:
                ref = expected[("untagged" if arm == "untagged" else "exact_tag", depth)]
                current = [row for row in rows if row["depth"] == depth]
                indexed = index(current)
                assert len(indexed) == (30 if depth == 12 else 10) and indexed.keys() == ref.keys()
                ordered = list(indexed)
                assert order.setdefault((cpu, depth), ordered) == ordered
                for key, row in indexed.items():
                    prior = ref[key]
                    for measured, canonical in zip([row["target"], *row["warm"]],
                                                   [prior["target"], *prior["warm"]], strict=True):
                        assert stable(measured) == stable(canonical), (arm, cpu, depth, key)
                        assert measured["elapsed_ns"] > 0 and measured["cpu_ns"] >= 0
                result[arm, cpu, depth] = indexed
    return result


def compare(left, right, key):
    ratios = [a[key] / b[key] for a, b in zip(left, right, strict=True)]
    return dict(ratios_by_cpu=dict(zip(CPUS, ratios, strict=True)), geometric_mean=geometric_mean(ratios),
                minimum=min(ratios), maximum=max(ratios))


def summarize(result, depth, regime=None):
    totals = {}
    for arm in ARMS:
        totals[arm] = []
        for cpu in CPUS:
            cases = result[arm, cpu, depth]
            selected = [row["target"] for row in cases.values() if regime is None or row["regime"] == regime]
            totals[arm].append({key: sum(row[key] for row in selected) for key in ("nodes", "elapsed_ns", "cpu_ns")})
    comparisons = {}
    for a, b in (("pre_fade", "exact_tag"), ("pre_fade", "untagged"), ("exact_tag", "untagged")):
        positions = {}
        for key in result[a, CPUS[0], depth]:
            if regime is not None and key[-1] != regime:
                continue
            ratios = [result[a, cpu, depth][key]["target"]["elapsed_ns"] /
                      result[b, cpu, depth][key]["target"]["elapsed_ns"] for cpu in CPUS]
            positions["/".join(map(str, key))] = median(ratios)
        comparisons[f"{a}_over_{b}"] = dict(
            **{key: compare(totals[a], totals[b], key) for key in ("elapsed_ns", "cpu_ns", "nodes")},
            position_median_elapsed_ratios=positions)
    return dict(totals_by_cpu={arm: dict(zip(CPUS, rows, strict=True)) for arm, rows in totals.items()},
                median_target_seconds={arm: median(row["elapsed_ns"] for row in rows) / 1e9
                                       for arm, rows in totals.items()}, comparisons=comparisons)


if __name__ == "__main__":
    directory = Path(sys.argv[1])
    plan, plan_sha = load_plan(directory)
    data = verify(plan, plan_sha, directory)
    memory = read(directory / "memory.json")
    assert len(memory) == 12
    available = [row["available_physical_bytes"] for row in memory if row["available_physical_bytes"] is not None]
    summary = dict(plan_sha256=plan_sha, min_sampled_available_physical_bytes=min(available, default=None),
                   verified_targets=18 * (30 + 10), verified_warmups=18 * (20 + 20),
                   d18=summarize(data, 18), d12=summarize(data, 12),
                   d12_cold=summarize(data, 12, "cold"), d12_warm=summarize(data, 12, "warm"))
    print(json.dumps(summary, indent=2, sort_keys=True))

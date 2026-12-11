"""Check fixtures, full iteration parity and the reduction in evaluator calls."""

from collections import Counter
import json
from pathlib import Path
from statistics import median
import sys

from probe_cache import ARMS, COUNTERS, DIAGNOSTICS, NET


def load(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8-sig").splitlines()]


def outcome(result):
    return {key: value for key, value in result.items() if key != "counts"}


def identity(row):
    return tuple(row[key] for key in ("opening", "role", "ply", "regime"))


def fixture_summary(raw, arm, manifest):
    header, *rows = load(raw / f"{arm}-fixtures-12.jsonl")
    assert header["arm"] == arm and header["sources"] == manifest[arm]
    counts = Counter(row["case"] for row in rows)
    assert counts == {
        "clock_crossing": 4, "seeded_bound": 6, "seeded_raw_only": 4,
        "ordering_move_at_different_clock": 1, "replace_deep_incompatible_entry": 1,
        "clock_100": 2, "negamax_mate_100": 1, "game_and_tree_twofold": 2,
        "null_boundary": 2, "ancestor_repetition": 8, "packed_range": 9,
        "seeded_pre_fade": 6,
    }
    for row in rows:
        case = row["case"]
        if case in ("clock_crossing", "seeded_bound", "seeded_raw_only", "clock_100"):
            assert row["warm"] == row["cold"], row
        if case == "seeded_bound":
            assert row["same_context"] == row["marker"], row
        if case == "ancestor_repetition":
            assert row["equal"] == (not row["same_clock"]), row
        if case == "seeded_pre_fade":
            assert row["score"] == row["expected"], row
            assert row["cross_hit"] == (arm == ARMS[1] and row["input"] == 9000), row
        if case == "packed_range":
            value = row["input"]
            assert row["stored"] == (value if -32767 <= value <= 32767 else -32768), row
    return dict(rows=len(rows), same_clock_repetition_mismatches=4)


def depth_summary(raw, depth, manifest):
    old = DIAGNOSTICS / "raw"
    _, *exact = load(old / f"exact_tag-d{depth}.jsonl")
    _, *untagged = load(old / f"untagged-d{depth}.jsonl")
    assert len(exact) == (30 if depth == 12 else 10)
    assert list(map(identity, exact)) == list(map(identity, untagged))
    results = {}
    for arm in ARMS:
        header, *rows = load(raw / f"{arm}-worker-{depth}.jsonl")
        assert (header["arm"], header["depth"], header["weights"]) == (arm, depth, NET)
        assert header["source_sha256"] == manifest[arm]["zsearch.py"]
        assert list(map(identity, rows)) == list(map(identity, exact))
        for current, expected in zip(rows, exact, strict=True):
            assert outcome(current["target"]) == outcome(expected["target"]), identity(current)
            assert list(map(outcome, current["warm"])) == list(map(outcome, expected["warm"])), identity(current)
        results[arm] = rows

    same, cross = (results[arm] for arm in ARMS)
    totals = {arm: Counter() for arm in ARMS}
    roots = []
    for a, b, c, u in zip(same, cross, exact, untagged, strict=True):
        for left, right, reference in zip([*a["warm"], a["target"]], [*b["warm"], b["target"]],
                                          [*c["warm"], c["target"]], strict=True):
            x, y = left["counts"], right["counts"]
            assert x["out_of_range"] == y["out_of_range"] == x["cross_clock_hits"] == 0
            assert x["pre_fade_calls"] == reference["counts"]["raw_evaluations"]
            assert x["pre_fade_calls"] - y["pre_fade_calls"] == y["cross_clock_hits"]
            assert y["static_hits"] - x["static_hits"] == y["cross_clock_hits"]
        for arm, row in zip(ARMS, (a, b), strict=True):
            totals[arm].update({key: row["target"]["counts"][key] for key in COUNTERS})
        opening, role, ply, regime = identity(b)
        candidate, control = b["target"], u["target"]
        roots.append(dict(opening=opening, role=role, ply=ply, regime=regime,
                          candidate_move=candidate["move"], untagged_move=control["move"],
                          nodes=candidate["nodes"], untagged_nodes=control["nodes"],
                          avoided_pre_fade_calls=candidate["counts"]["cross_clock_hits"]))

    exact_calls = totals[ARMS[0]]["pre_fade_calls"]
    avoided = totals[ARMS[1]]["cross_clock_hits"]
    warm = [row for row in roots if row["regime"] == "warm"]
    move_differences = [row["opening"] for row in warm if row["candidate_move"] != row["untagged_move"]]
    return dict(targets=len(roots), warmups=sum(len(row["warm"]) for row in same), counters=totals,
                pre_fade_calls_avoided=avoided, pre_fade_percent_avoided=100 * avoided / exact_calls,
                nodes=sum(row["nodes"] for row in roots), untagged_nodes=sum(row["untagged_nodes"] for row in roots),
                warm_median_nodes_percent_vs_untagged=median(
                    100 * (row["nodes"] / row["untagged_nodes"] - 1) for row in warm),
                warm_move_differences_vs_untagged=move_differences, roots=roots)


if __name__ == "__main__":
    directory = Path(sys.argv[1])
    manifest = json.loads((directory / "manifest.json").read_bytes())
    assert all(files["weights.npz"] == NET for files in manifest.values())
    header, parity = load(directory / "parity-lazy.jsonl")
    assert header["arm"] == ARMS[1] and header["sources"] == manifest[ARMS[1]]
    assert parity["history_evaluations"] == parity["history_boards"] * 101
    assert parity["compared_scores"] == parity["history_evaluations"] + 8 * 6 * 3
    assert parity["synthetic_clamp_checks"] == 6
    summary = dict(parity=parity, fixtures={arm: fixture_summary(directory, arm, manifest) for arm in ARMS},
                   search={depth: depth_summary(directory, depth, manifest) for depth in (12, 18)})
    print(json.dumps(summary, indent=2, sort_keys=True))

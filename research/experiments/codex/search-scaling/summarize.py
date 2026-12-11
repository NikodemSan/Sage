"""Check complete move coverage and paired deltas at both oracle depths."""

from collections import Counter
import json
from pathlib import Path
from statistics import median
import sys

from probe import DEPTHS, NETS, ORACLE_DEPTHS, choices, digest, read, sage_choice


def summarize(directory):
    plan_path = directory / "plan.json"
    plan = read(plan_path)
    assert plan["cases_sha256"] == digest(directory / "cases.json")
    hashes = plan["engines"]
    assert {name for name in hashes["net4"] if hashes["net4"][name] != hashes["net5a"][name]} == {"weights.npz"}
    cases = read(directory / "cases.json")
    for path in directory.glob("*-cpu*.json"):
        assert digest(plan_path) == read(path)["plan_sha256"], path
    sage = choices(directory)
    results = [entry for path in sorted(directory.glob("oracle-cpu*.json")) for entry in read(path)["rows"]]
    oracle = {entry["case"]: entry for entry in results}
    assert len(results) == len(cases) == len(oracle) and set(oracle) == set(range(len(cases)))
    arms = [f"{net}_d{depth}" for net in NETS for depth in DEPTHS]
    probes = []
    for index, case in enumerate(cases):
        result = {f"{net}_d{depth}": sage_choice(sage[net][index], depth) for net in NETS for depth in DEPTHS}
        candidates = oracle[index]["candidates"]
        scores = {depth: {row["pv"][0]: row["cp"] for row in candidates[str(depth)]} for depth in ORACLE_DEPTHS}
        expected = {data["move"] for data in result.values()} | {
            case["played"], case.get("older_best", case["played"]), oracle[index]["root"]["pv"][0]}
        assert all(set(scored) == expected for scored in scores.values())
        assert all(row["depth"] == depth for depth in ORACLE_DEPTHS for row in candidates[str(depth)])
        regret = {arm: {depth: max(scored.values()) - scored[move] for depth, scored in scores.items()}
                  for arm, move in [(arm, data["move"]) for arm, data in result.items()] + [("played", case["played"])]}
        probes.append(dict(case=index, group=case["group"], game=case["game"], choices=result, regret=regret,
                           sf_root_move=oracle[index]["root"]["pv"][0]))

    def compare(a, b, items):
        # Positive delta means the candidate (b) reduced the gap to the best tested move.
        threshold = plan["evidence_threshold_cp"]
        bins = Counter()
        details = []
        for row in items:
            deltas = {depth: row["regret"][a][depth] - row["regret"][b][depth] for depth in ORACLE_DEPTHS}
            if min(deltas.values()) >= threshold:
                label = "better"
            elif max(deltas.values()) <= -threshold:
                label = "worse"
            elif all(abs(value) < threshold for value in deltas.values()):
                label = "small"
            else:
                label = "depth_sensitive"
            bins[label] += 1
            details.append(dict(case=row["case"], assessment=label, delta_cp=deltas))
        return dict(counts=dict(bins), details=details)

    groups = {}
    for group in ("all", "quiet_loss", "tactical_loss", "control"):
        items = [row for row in probes if group == "all" or row["group"] == group]
        medians = {name: {depth: median(row["regret"][name][depth] for row in items) for depth in ORACLE_DEPTHS}
                   for name in [*arms, "played"]}
        severe = {name: [row["case"] for row in items if min(row["regret"][name].values()) >= plan["large_error_cp"]]
                  for name in [*arms, "played"]}
        gaps = {arm: dict(median_nodes=median(row["choices"][arm]["nodes"] for row in items),
                          played_move_repeats=sum(row["choices"][arm]["move"] == cases[row["case"]]["played"]
                                                for row in items)) for arm in arms}
        compare_pairs = (("net4_d12", "net4_d18"), ("net5a_d12", "net5a_d18"),
                         ("net4_d12", "net5a_d12"), ("net4_d18", "net5a_d18"))
        groups[group] = dict(size=len(items), medians=medians, severe_cases=severe, sage=gaps,
                             comparisons={f"{a}_to_{b}": compare(a, b, items) for a, b in compare_pairs})
    return dict(plan_sha256=digest(plan_path), groups=groups, probes=probes)


if __name__ == "__main__":
    print(json.dumps(summarize(Path(sys.argv[1])), indent=2, sort_keys=True))

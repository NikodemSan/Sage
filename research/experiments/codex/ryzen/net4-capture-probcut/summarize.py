"""Verify and grade the paired search comparison."""

from collections import Counter
from statistics import median
from pathlib import Path

from screen import ARMS, CPUS, HARD_MS, ORACLE_DEPTHS, PROBE_DEPTH, group_runs, read, sha, write


def iterations(row):
    return {it["depth"]: (it["move"], it["score_cp"], it["nodes"])
            for it in row["info"]["iterations"]}


def main():
    plan = read("plan.json")
    assert plan["summary_sha256"] == sha(Path(__file__))
    cases = read("cases.json")
    arms = group_runs()
    oracle = {row["case"]: row for lane in range(len(CPUS)) for row in read(f"raw/oracle-{lane}.json")}
    assert set(oracle) == set(range(len(cases)))
    results, d14_costs, jitter = [], [], []
    verified = 0
    reports = {group: [Counter(), Counter()] for group in {case["group"] for case in cases}}
    repeated = {group: Counter() for group in reports}
    for index, case in enumerate(cases):
        probe = arms["probe", "probe"][index]
        assert 0 <= probe["probcut"][2] <= probe["probcut"][1] <= probe["probcut"][0]
        checked = iterations(probe)
        comparisons = []
        for rep in range(2):
            pin, candidate = (arms[arm, str(rep)][index] for arm in ARMS)
            original, changed = iterations(pin), iterations(candidate)
            for depth in checked.keys() & changed.keys():
                assert checked[depth] == changed[depth], (index, rep, depth, checked[depth], changed[depth])
                verified += 1
            for arm, record in zip(ARMS, (pin, candidate), strict=True):
                assert record["depth"] == max(iterations(record))
                assert record["info"]["stats"]["stop"] or abs(record["score"]) > 31000
                if record["wall_ms"] > HARD_MS + 50:
                    jitter.append((index, rep, arm, record["wall_ms"]))
            if PROBE_DEPTH in original and PROBE_DEPTH in changed:
                d14_costs.append(changed[PROBE_DEPTH][2] / original[PROBE_DEPTH][2] - 1)
            difference = [0] * len(ORACLE_DEPTHS)
            if pin["move"] == candidate["move"]:
                grade = "same"
            else:
                scores = oracle[index]["scores"]
                difference = [scores[candidate["move"]][str(d)]["cp"] - scores[pin["move"]][str(d)]["cp"]
                              for d in ORACLE_DEPTHS]
                grade = "better" if min(difference) >= 30 else "worse" if max(difference) <= -30 else "unclear"
            reports[case["group"]][rep][grade] += 1
            comparisons.append(dict(grade=grade, difference=difference,
                                    pin=[pin["move"], pin["depth"], pin["score"]],
                                    candidate=[candidate["move"], candidate["depth"], candidate["score"]]))
        first, second = (row["grade"] for row in comparisons)
        repeated[case["group"]][first if first == second else "mixed"] += 1
        results.append(dict(case=index, game=case["game"], group=case["group"], runs=comparisons,
                            probcut=probe["probcut"], probe_nodes=probe["info"]["stats"]["nodes"]))
    arm_stats = {}
    for arm in ARMS:
        ran = [row for rep in range(2) for row in arms[arm, str(rep)].values()]
        arm_stats[arm] = dict(depth_median=median(row["depth"] for row in ran),
                             timed_nodes_median=median(row["info"]["stats"]["nodes"] for row in ran),
                             max_wall_ms=max(row["wall_ms"] for row in ran),
                             min_cpu_wall_fraction=min(row["cpu_ms"] / row["wall_ms"] for row in ran
                                                       if row["wall_ms"] > 1000),
                             hard_stops=sum(row["info"]["stats"]["stop"] for row in ran))
    net = [sum(arms[rep]["better"] - arms[rep]["worse"] for arms in reports.values()) for rep in range(2)]
    median_cost = median(d14_costs)
    eligible = (sum(counts["worse"] for counts in repeated.values()) <= 1
                and min(net) >= 0 and median_cost <= -0.03 and not jitter)
    data = dict(advance=eligible, comparison_by_group=reports, repeated=repeated, net=net, arm_stats=arm_stats,
                median_d14_nodes_pct=100 * median_cost, d14_shared=len(d14_costs), jitter=jitter,
                candidate_probe_iterations_verified=verified, probe_counts=dict(zip(("legal_attempts", "qsearch_passes", "cutoffs"),
                                      (sum(column) for column in zip(*(row["probcut"] for row in results))))),
                probe_nodes=sum(r["probe_nodes"] for r in results), cases=results)
    write("SUMMARY.json", data)
    print({key: val for key, val in data.items() if key != "cases"}, flush=True)


if __name__ == "__main__":
    main()

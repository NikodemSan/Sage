"""Verify both repetitions and summarize candidate-versus-pin evidence."""
from collections import Counter
import statistics as st

from screen import ARMS, ORACLE_DEPTHS, PROBE_DEPTH, group_runs, read, write


def rank(deltas):
    if all(d >= 30 for d in deltas):
        return "better"
    if all(d <= -30 for d in deltas):
        return "worse"
    return "unclear"


def iteration_signature(record):
    return {it["depth"]: (it["move"], it["score_cp"], it["nodes"])
            for it in record["info"]["iterations"]}


def main():
    cases = read("cases.json")
    arms = group_runs()
    oracle = {entry["case"]: entry for lane in range(6) for entry in read(f"raw/oracle-{lane}.json")}
    assert set(oracle) == set(range(len(cases)))
    out = []
    reps = {group: [Counter(), Counter()] for group in ("loss", "control")}
    confirmed = {group: Counter() for group in ("loss", "control")}
    jitter = []
    depth_delta = []
    d14_ratios = []
    node_ratios = []
    overlap_verified = 0
    fell = []
    stop = Counter()
    for index, case in enumerate(cases):
        probe = arms[("probe", "probe")][index]
        assert 0 <= probe["extra"] <= probe["mild"] <= probe["quiet"]
        sig_probe = iteration_signature(probe)
        output = dict(case=index, game=case["game"], group=case["group"], prefix_plies=len(case["prefix"]),
                      probe={field: probe[field] for field in ("depth", "quiet", "mild", "extra")},
                      comparisons=[])
        for rep in range(2):
            pin, candidate = [arms[(arm, str(rep))][index] for arm in ARMS]
            sig_pin, sig_candidate = [iteration_signature(record) for record in (pin, candidate)]
            for d in sig_probe.keys() & sig_pin.keys():
                assert sig_probe[d] == sig_pin[d], (index, rep, d, sig_probe[d], sig_pin[d])
                overlap_verified += 1
            for label, rec in zip(ARMS, (pin, candidate), strict=True):
                assert rec["depth"] == max(iteration_signature(rec))
                if rec["info"]["stats"]["stop"]:
                    stop[label] += 1
                if rec["wall_ms"] > 1550:
                    jitter.append(dict(case=index, replicate=rep, arm=label, wall_ms=rec["wall_ms"]))
                if not rec["info"]["stats"]["stop"]:
                    fell.append(dict(case=index, replicate=rep, arm=label, depth=rec["depth"],
                                     score=rec["score"], ms=rec["wall_ms"]))
                    assert abs(rec["score"]) > 31000
            if pin["move"] == candidate["move"]:
                label = "same"
                deltas = [0] * len(ORACLE_DEPTHS)
            else:
                grades = oracle[index]["scores"]
                deltas = [grades[candidate["move"]][str(d)]["cp"] - grades[pin["move"]][str(d)]["cp"]
                          for d in ORACLE_DEPTHS]
                label = rank(deltas)
            reps[case["group"]][rep][label] += 1
            depth_delta.append(candidate["depth"] - pin["depth"])
            if PROBE_DEPTH in sig_pin and PROBE_DEPTH in sig_candidate:
                d14_ratios.append(sig_candidate[PROBE_DEPTH][2]/sig_pin[PROBE_DEPTH][2] - 1)
            node_ratios.append(candidate["info"]["stats"]["nodes"]/pin["info"]["stats"]["nodes"] - 1)
            output["comparisons"].append(dict(
                replicate=rep, result=label, deltas_cp=deltas,
                arms={arm: {key: value for key, value in rec.items() if key != "info"}
                      for arm, rec in zip(ARMS, (pin, candidate), strict=True)},
                last_full_iteration={arm: rec["info"]["iterations"][-1]
                                     for arm, rec in zip(ARMS, (pin, candidate), strict=True)}))
        labels = [row["result"] for row in output["comparisons"]]
        stable = labels[0] if labels[0] == labels[1] else "mixed"
        confirmed[case["group"]][stable] += 1
        output["repeat_result"] = stable
        out.append(output)
    landed = {arm: [r for (label, _), rows in arms.items() if label == arm for r in rows.values()]
              for arm in ARMS}
    by_arm = {arm: dict(
        median_depth=st.median(r["depth"] for r in records),
        median_wall_ms=st.median(r["wall_ms"] for r in records),
        median_nodes=st.median(r["info"]["stats"]["nodes"] for r in records),
        minimum_cpu_wall_fraction=min(r["cpu_ms"]/r["wall_ms"] for r in records if r["wall_ms"] > 1000),
        best_from_partial=sum(r["info"]["partial_iteration_used"] for r in records),
        hard_stops=stop[arm],
        longest_wall_ms=max(r["wall_ms"] for r in records))
        for arm, records in landed.items()}
    counts = Counter()
    for row in out:
        for key in ("quiet", "mild", "extra"):
            counts[key] += row["probe"][key]
    net = [sum(reps[g][rep]["better"] - reps[g][rep]["worse"] for g in reps) for rep in range(2)]
    advance = (confirmed["loss"]["better"] >= 3 and sum(c["worse"] for c in confirmed.values()) == 0
               and min(net) >= 2)
    summary = dict(
        provisional_threshold_met=advance, grade_counts=reps, repeated_grade_counts=confirmed,
        net_meaningful_by_replicate=net, paired_depth_distribution=Counter(depth_delta),
        d14_shared_count=len(d14_ratios), d14_median_nodes_pct=100*st.median(d14_ratios),
        timed_median_paired_nodes_pct=100*st.median(node_ratios), arm_stats=by_arm, deadlines_over_1550ms=jitter,
        early_mates=fell, probe_counts=counts, verified_probe_iteration_matches=overlap_verified,
        dynamically_affected_case_count=sum(row["probe"]["extra"] > 0 for row in out),
        case_results=out)
    write("SUMMARY.json", summary)
    print({k: v for k, v in summary.items() if k != "case_results"})


if __name__ == "__main__":
    main()

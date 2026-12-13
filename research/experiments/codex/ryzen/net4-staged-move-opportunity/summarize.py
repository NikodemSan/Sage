"""Check clean/instrumented parity and report the eligible cached-move opportunity."""

from collections import Counter
from statistics import median

from screen import CPUS, read, sha, write, ROOT


def records(label, manifest):
    rows = {}
    for lane, cpu in enumerate(CPUS):
        run = read(f"raw/{label}-{lane}.json")
        assert run["plan_sha256"] == manifest and run["cpu"] == cpu
        for row in run["records"]:
            index = row["index"]
            assert index % len(CPUS) == lane and index not in rows
            rows[index] = row
    return rows


def percentage(n, d):
    return round(100 * n / d, 3) if d else None


def aggregate(rows):
    counters = Counter()
    for row in rows:
        counters.update(row["counters"])
    nodes = sum(row["nodes"] for row in rows)
    main_nodes = nodes - counters["qnodes"]
    loops = counters["move_lists"]
    strict = counters["eligible_tt_cuts"]
    early = counters["tt_first_cuts"]
    all_candidates = counters["generated"]
    return {
        "positions": len(rows),
        "iterations_verified": sum(row["iterations_verified"] for row in rows),
        "nodes": nodes,
        "main_nodes": main_nodes,
        **counters,
        "qnodes_pct_of_counted_nodes": percentage(counters["qnodes"], nodes),
        "all_tt_first_cuts_pct_of_move_lists": percentage(early, loops),
        "all_tt_first_cuts_pct_of_loop_cuts": percentage(early, counters["loop_cuts"]),
        "conservative_cuts_pct_of_main_nodes": percentage(strict, main_nodes),
        "conservative_cuts_pct_of_move_lists": percentage(strict, loops),
        "conservative_cuts_pct_of_eligible_legal_hints": percentage(strict, counters["eligible_tt_legal"]),
        "conservative_other_moves_pct_of_generated": percentage(counters["eligible_other_moves"], all_candidates),
        "median_per_position_conservative_cuts_pct_of_move_lists": round(
            median(row["conservative_cuts_pct_of_move_lists"] for row in rows), 3),
        "min_per_position_conservative_cuts_pct_of_move_lists": min(
            row["conservative_cuts_pct_of_move_lists"] for row in rows),
        "max_per_position_conservative_cuts_pct_of_move_lists": max(
            row["conservative_cuts_pct_of_move_lists"] for row in rows),
        "positions_at_or_above_ten_pct": sum(row["conservative_cuts_pct_of_move_lists"] >= 10 for row in rows),
    }


def main():
    manifest = sha(ROOT / "plan.json")
    plan = read("plan.json")
    assert sha(ROOT / "cases.json") == plan["cases_sha256"]
    cases = read("cases.json")
    clean = records("pin", manifest)
    probe = records("probe", manifest)
    assert clean.keys() == probe.keys() == set(range(len(cases)))
    rows = []
    for index, case in enumerate(cases):
        original = clean[index]
        row = probe[index]
        for field in ("iterations", "move", "score", "depth", "nodes"):
            assert original[field] == row[field], (index, field, original[field], row[field])
        c = row["counters"]
        assert c["move_lists"] + c["tt_bound_cuts"] <= row["nodes"] - c["qnodes"]
        assert c["eligible_tt_cuts"] <= c["eligible_tt_legal"] <= c["eligible_tt_hints"] <= c["move_lists"]
        assert c["eligible_tt_cuts"] <= c["tt_first_cuts"] <= c["loop_cuts"] <= c["move_lists"]
        assert c["eligible_other_moves"] <= c["tt_first_other_moves"] <= c["generated"]
        rows.append(dict(index=index, game=case["game"], group=case["group"], phase=case.get("phase"),
                         outcome=case.get("outcome"), move=row["move"], score=row["score"],
                         depth=row["depth"], nodes=row["nodes"], counters=c,
                         conservative_cuts_pct_of_move_lists=percentage(c["eligible_tt_cuts"], c["move_lists"]),
                         iterations_verified=len(row["iterations"])))
    ordinary = [row for row in rows if row["group"] == "ordinary"]
    summary = dict(
        plan_sha256=manifest,
        ordinary=aggregate(ordinary),
        outcome_counts=dict(Counter(row["outcome"] for row in ordinary)),
        by_phase={phase: aggregate([row for row in ordinary if row["phase"] == phase])
                  for phase in ("early", "middle", "late")},
        saved_losses=aggregate([row for row in rows if row["group"] == "saved_loss"]),
        results=rows,
    )
    write("SUMMARY.json", summary)
    for label in ("ordinary", "outcome_counts", "by_phase", "saved_losses"):
        print(label, summary[label])


if __name__ == "__main__":
    main()


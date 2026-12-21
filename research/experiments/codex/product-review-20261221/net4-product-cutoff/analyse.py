"""Offline audit of all fixed-node decisions, exact forced lines and frozen gates."""
from collections import Counter, defaultdict
import os
import statistics
from build import R, NODES, JUDGE, DIAGNOSTICS, read, sha, save
from screen import (check_lock, verify_record, checked_decisions, checked_grades,
                    line_file, N)


def clip(cp):
    return min(300, max(-300, cp))


def value2(v):
    # Integer units of 1/2,000 expected score.
    w, d, loss = v["wdl"]
    assert w + d + loss == 1000 and min(w, d, loss) >= 0
    return 2 * w + d


def contrasts(rows, grades):
    lookup = {g["id"]: g for g in grades}
    result = []
    for row in rows:
        a, b = row["control"], row["trial"]
        change = a["move"] != b["move"]
        assert change == (row["id"] in lookup)
        delta, wdl = 0, 0
        if change:
            vals = lookup[row["id"]]["grades"]
            pair = [vals[target["move"]]["trace"][-1] for target in (a, b)]
            delta = clip(pair[1]["cp"]) - clip(pair[0]["cp"])
            wdl = value2(pair[1]) - value2(pair[0])
        cost = (b["ns"] * a["nodes"]) / (a["ns"] * b["nodes"])
        data = {k: row[k] for k in ("id", "game", "eco", "ply", "pieces", "side", "order")}
        data.update(control=a["move"], trial=b["move"], change=change, delta=delta, wdl2=wdl,
                    per_node_ratio=cost, half=row["id"] // 6 % 2, cpu=row["cpu"],
                    fixed=a["nodes"] == b["nodes"] == NODES, depth_diff=b["depth"] - a["depth"],
                    partial_control=a["partial"], partial_trial=b["partial"])
        result.append(data)
    return result


def describe(rows):
    n = len(rows)
    if n == 0:
        return {"n": 0}
    return dict(n=n, moves_changed=sum(r["change"] for r in rows),
                mean_cp=sum(r["delta"] for r in rows) / n,
                mean_expected_score=sum(r["wdl2"] for r in rows) / (n * 2000),
                gains40=sum(r["delta"] >= 40 for r in rows),
                losses40=sum(r["delta"] <= -40 for r in rows),
                expected_gains08=sum(r["wdl2"] >= 160 for r in rows),
                expected_losses08=sum(r["wdl2"] <= -160 for r in rows),
                mean_depth_change=sum(r["depth_diff"] for r in rows) / n,
                median_per_node_ratio=statistics.median(r["per_node_ratio"] for r in rows),
                partial_control=sum(r["partial_control"] for r in rows),
                partial_trial=sum(r["partial_trial"] for r in rows))


def bootstrap(rows, grouped):
    import numpy as np
    groups = defaultdict(list)
    for r in rows:
        key = r["eco"][:2] if grouped else r["game"]
        groups[key].append(r)
    bins = list(groups.values())
    size = np.array(list(map(len, bins)), dtype=np.int64)
    score = np.array([sum(r["delta"] for r in block) for block in bins], dtype=np.int64)
    wdl2 = np.array([sum(r["wdl2"] for r in block) for block in bins], dtype=np.int64)
    n = len(bins)
    seed = 19122642 if grouped else 19122641
    rng = np.random.default_rng(seed)
    boot = []
    for _ in range(40):
        idx = rng.integers(n, size=(500, n), dtype=np.int32)
        den = size[idx].sum(1)
        boot.append(np.column_stack((score[idx].sum(1) / den, wdl2[idx].sum(1) / den / 2000)))
    intervals = np.percentile(np.vstack(boot), [2.5, 97.5], axis=0)
    return dict(groups=n, reps=20000, seed=seed, cp=intervals[:, 0].tolist(),
                expected_score=intervals[:, 1].tolist())


def tests(full, interval, halves, crowded):
    return {
        "mean_cp": full["mean_cp"] >= 0.50,
        "positive_lower_cp": interval["cp"][0] > 0,
        "wdl": full["mean_expected_score"] > 0,
        "halves": min(r["mean_cp"] for r in halves) >= 0,
        "crowded": crowded["mean_cp"] >= 0,
        "large_swings": full["gains40"] > full["losses40"],
        "cost": full["median_per_node_ratio"] <= 1.03,
    }


def verified_material():
    check_lock()
    v = verify_record(R / "verified.json")
    for name, digest in v["evidence"].items():
        assert sha(R / name) == digest, name
    rows, passive = checked_decisions()
    grades = checked_grades(rows)
    assert len(rows) == N == v["rows"] and len(grades) == v["changed"]
    assert passive == v["passive"]
    for filename, expected in (("search.jsonl", rows), ("grades.jsonl", grades)):
        assert (R / filename).is_file()
        line_file(R / filename, expected)
    return v, rows, grades


def retain(name, result):
    p = R / name
    if p.exists():
        assert read(p) == result
    else:
        save(p, result)


def main():
    os.environ.update(OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1", MKL_NUM_THREADS="1")
    v, rows, grades = verified_material()
    paired = contrasts(rows, grades)
    quota = Counter(sum(r["pieces"] > k for k in (11, 15, 21)) for r in paired)
    assert [quota[k] for k in range(4)] == [120, 120, 180, 300]
    assert all(7 <= r["pieces"] <= 32 for r in paired)
    assert Counter(r["side"] for r in paired) == {"w": 360, "b": 360}
    assert Counter(r["half"] for r in paired) == {0: 360, 1: 360}
    full = describe(paired)
    by = {}
    for field in ("side", "half", "order", "cpu", "fixed"):
        by[field] = {str(k): describe([r for r in paired if r[field] == k])
                     for k in sorted({r[field] for r in paired})}
    by["material"] = {f"{lo}-{hi}": describe([r for r in paired if lo <= r["pieces"] <= hi])
                      for lo, hi in ((7, 11), (12, 15), (16, 21), (22, 32))}
    by["eco_prefix"] = {k: describe([r for r in paired if r["eco"][:2] == k])
                        for k in sorted({r["eco"][:2] for r in paired})}
    by["either_partial"] = {str(k): describe([r for r in paired
        if bool(r["partial_trial"] or r["partial_control"]) == k]) for k in (True, False)}
    interval = bootstrap(paired, False)
    gates = tests(full, interval, list(by["half"].values()), by["material"]["22-32"])
    amount = {}
    for name in ("control", "trial"):
        nodes = sum(r[name]["nodes"] for r in rows)
        ns = sum(r[name]["ns"] for r in rows)
        amount[name] = dict(nodes=nodes, elapsed_ns=ns, nps=nodes * 1e9 / ns,
                            counters={k: sum(r[name]["diagnostics"][k] for r in rows)
                                      for k in DIAGNOSTICS})
    retain("contrasts.json", paired)
    result = dict(experiment="Product 1024 speculative cutoff margins, fixed nodes", verified=sha(R / "verified.json"),
                  contrasts=sha(R / "contrasts.json"), panel=full, confidence=interval,
                  eco_sensitivity=bootstrap(paired, True), checks=gates, passed=all(gates.values()),
                  by=by, passive=v["passive"], totals=amount, judge_cap=JUDGE,
                  scope="Development proxy. Timings include diagnostic overhead. No Elo estimate.")
    retain("result.json", result)
    retain("result-hashes.json", {name: sha(R / name) for name in
                                 ("verified.json", "contrasts.json", "result.json", "lock.json")})
    print("Panel", full)
    print("95% by game", interval)
    print("Checks", gates, "Passed", result["passed"])


if __name__ == "__main__":
    main()

import json, csv, collections, statistics as st
RE = json.load(open("replay_eval.json"))
M = {(r["tag"], int(r["idx"])): r for r in csv.DictReader(open("mistakes.csv")) if r["kind"] in ("decisive","biggest_drop_no_single_decisive")}
cl = lambda x: max(-1500, min(1500, x))
byk = collections.defaultdict(dict)
for r in RE:
    if r["mode"] in ("normal","long"): byk[(r["tag"], r["idx"])][r["mode"]] = r
agg = collections.defaultdict(lambda: collections.Counter())
for k, d in byk.items():
    m = M[k]; ph = m["phase"]; pre = int(m["pre_cp"])
    for mode in ("normal","long"):
        r = d[mode]
        loss = pre - cl(r["sf_after"])
        agg[ph][mode+"_ge100"] += loss >= 100; agg[ph][mode+"_same"] += r["sage_move"] == m["uci"]
    agg[ph]["n"] += 1
    agg["pre>-100" if pre > -100 else "pre<=-100"]["n"] += 1
    agg["pre>-100" if pre > -100 else "pre<=-100"]["long_ge100"] += (pre - cl(d["long"]["sf_after"])) >= 100
    agg["pre>-100" if pre > -100 else "pre<=-100"]["normal_ge100"] += (pre - cl(d["normal"]["sf_after"])) >= 100
for k, v in agg.items(): print(k, dict(v))
# phase-specific stats of decisive
R = [m for m in M.values()]
for ph in ("opening","middlegame","endgame"):
    v = [m for m in R if m["phase"] == ph]
    print(ph, len(v), "mean loss", st.mean(int(m["loss"]) for m in v), "median ply", st.median(int(m["ply"]) for m in v), "pre mean", st.mean(int(m["pre_cp"]) for m in v), "time", st.mean(float(m["time_spent"]) for m in v if m["time_spent"]), "pre>-100:", sum(1 for m in v if int(m["pre_cp"]) > -100))
# turning-point subset (pre > -100): type split
tp = [m for m in R if int(m["pre_cp"]) > -100]
print("turning points", len(tp), collections.Counter(m["phase"] for m in tp), collections.Counter(m["type"] for m in tp).most_common())
# endgame details: pre_cp of endgame decisive and whether pre>=... conversions

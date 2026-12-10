import csv, collections, statistics as st, json
R = list(csv.DictReader(open("mistakes.csv")))
for r in R:
    for k in ("ply","loss","pre_cp","post_cp","q","npm","swing","npieces"): r[k] = int(r[k])
    r["clock"] = float(r["clock"]); r["time_spent"] = float(r["time_spent"]) if r["time_spent"] else None
dec = [r for r in R if r["kind"] in ("decisive","biggest_drop_no_single_decisive")]
print("decisive", len(dec))
print("phase", collections.Counter(r["phase"] for r in dec))
print("type", collections.Counter(r["type"] for r in dec).most_common())
ct = collections.Counter((r["phase"], r["type"]) for r in dec)
for k, v in sorted(ct.items()): print(k, v)
print("by variant", collections.Counter(r["tag"] for r in dec))
for t in sorted({r["tag"] for r in dec}):
    print(t, collections.Counter(r["phase"] for r in dec if r["tag"]==t), collections.Counter(r["type"].split(":")[0] for r in dec if r["tag"]==t))
print("loss stats", st.mean(r["loss"] for r in dec), st.median(r["loss"] for r in dec))
print("ply stats: median", st.median(r["ply"] for r in dec), "quartiles", st.quantiles([r["ply"] for r in dec], n=4))
print("pre_cp: mean", st.mean(r["pre_cp"] for r in dec), "buckets", collections.Counter(("<-100" if r["pre_cp"]<-100 else "-100..100" if r["pre_cp"]<=100 else ">100") for r in dec))
print("loss buckets", collections.Counter(("100-199" if r["loss"]<200 else "200-399" if r["loss"]<400 else "400+") for r in dec))
print("clock at decisive: mean", st.mean(r["clock"] for r in dec), "n<2s", sum(1 for r in dec if r["clock"]<2), "n<1s", sum(1 for r in dec if r["clock"]<1))
ts = [r["time_spent"] for r in dec if r["time_spent"] is not None]
print("time spent on decisive move mean", st.mean(ts), "median", st.median(ts))
# compare with all sage moves in same phase: from pass1 later
# taha contrast
tm = [r for r in R if r["who"]=="taha"]
print("taha big mistakes", len(tm), collections.Counter(r["phase"] for r in tm), collections.Counter(r["type"] for r in tm).most_common())
db = [r for r in R if r["kind"]=="draw_blown_advantage"]
print("draw blown", len(db), collections.Counter(r["phase"] for r in db), collections.Counter(r["type"] for r in db).most_common())
bd = [r for r in R if r["kind"]=="biggest_drop"]
print("biggest drop (extra)", len(bd), collections.Counter(r["type"] for r in bd).most_common())

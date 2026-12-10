import json, collections, statistics as st
G = json.load(open("pass1.json"))
print(len(G), "games")
res = collections.Counter(); 
byv = collections.defaultdict(collections.Counter)
for g in G: byv[g["tag"]][g["sage_score"]] += 1
for t, c in byv.items(): print(t, dict(c))
# time per move by phase & side
tm = collections.defaultdict(list)
for g in G:
    for m in g["moves"]:
        if m["t"] is None: continue
        tm[("sage" if m["sage"] else "taha", m["phase"])].append(m["t"])
for k, v in sorted(tm.items()): print(k, len(v), round(st.mean(v), 3), round(st.median(v), 3))
# time per move by ply bucket
tb = collections.defaultdict(list)
for g in G:
    for m in g["moves"]:
        if m["t"] is None: continue
        b = min(m["ply"] // 20, 8)
        tb[("sage" if m["sage"] else "taha", b)].append(m["t"])
for k, v in sorted(tb.items()): print(k, len(v), round(st.mean(v), 3))
# min clock
mc = collections.defaultdict(list)
for g in G:
    for s in (True, False):
        cl = [m["clock"] for m in g["moves"] if m["sage"] == s]
        mc[s].append(min(cl))
print("min clock sage", st.mean(mc[True]), "taha", st.mean(mc[False]))
print("games with sage clock<1s", sum(1 for x in mc[True] if x < 1), "taha", sum(1 for x in mc[False] if x < 1))
# eval trajectory (sage pov, d16) at ply marks for lost/draw/win games
for sc in (0, .5, 1):
    gs = [g for g in G if g["sage_score"] == sc]
    out = []
    for p in (1, 10, 20, 30, 40, 60, 80):
        v = []
        for g in gs:
            if p - 1 < len(g["moves"]):
                m = g["moves"][p - 1]
                v.append(max(-1000, min(1000, m["before"] if m["sage"] else -m["before"])))
        out.append((p, round(st.mean(v)), len(v)))
    print("score", sc, len(gs), out, "avg nply", round(st.mean(g["nply"] for g in gs)))
# start-eval of book by colour
for tag in sorted(byv):
    v = [(g["moves"][0]["before"] if g["moves"][0]["sage"] else -g["moves"][0]["before"]) for g in G if g["tag"] == tag]
    print(tag, "mean start eval (sage pov, SF d16)", round(st.mean(v)))
# game length distributions for lost games, termination
tc = collections.Counter((g["sage_score"], g["term"]) for g in G); print(tc)
# sage color results
cc = collections.defaultdict(list)
for g in G: cc[g["sage_white"]].append(g["sage_score"])
print({k: round(st.mean(v), 3) for k, v in cc.items()})

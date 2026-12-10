import json, collections, statistics as st, chess
RE = json.load(open("replay_eval.json")); TE = json.load(open("treplay_eval.json"))
G = json.load(open("pass1.json")); gm = {(g["tag"], g["idx"]): g for g in G}
cl = lambda x: max(-1500, min(1500, x))
S = {(r["tag"], r["idx"], r["i"]): r for r in RE if r["mode"] == "sample"}
T = {(r["tag"], r["idx"], r["i"]): r for r in TE}
keys = [k for k in T if k in S and S[k]["score"] is not None and T[k]["score"] is not None and S[k]["sf_after"] is not None and T[k]["sf_after"] is not None and (S[k]["depth"] or 0) > 1 and (T[k]["depth"] or 0) > 1]
print("common positions", len(keys))
def pc(fen):
    b = chess.Board(fen)
    q = len(b.pieces(chess.QUEEN, True)) + len(b.pieces(chess.QUEEN, False))
    npm = sum(v*(len(b.pieces(p, True)) + len(b.pieces(p, False))) for p, v in ((2,3),(3,3),(4,5),(5,9)))
    n = sum(len(b.pieces(p, c)) for p in (2,3,4,5) for c in (True, False))
    return q, npm, n
def rep(name, f):
    for side, R in (("sage", S), ("taha", T)):
        e = []; acpl = []
        for k in keys:
            if not f(pc(R[k]["fen"])): continue
            r = R[k]; e.append(cl(r["score"]) - cl(r["sf_after"]))
            m = gm[(k[0], k[1] - 100000)]["moves"][k[2]]
            if abs(m["before"]) <= 500: acpl.append(max(0, m["before"] - cl(r["sf_after"])))
        if e: print(name, side, "n", len(e), "mean err %+.1f" % st.mean(e), "median %+.0f" % st.median(e), "mean|err| %.1f" % st.mean(abs(x) for x in e), ">=+100: %.3f" % (sum(1 for x in e if x >= 100)/len(e)), "<=-100: %.3f" % (sum(1 for x in e if x <= -100)/len(e)), "ACPL(replay move) %.1f" % st.mean(acpl), "share loss>=100 %.3f" % (sum(1 for x in acpl if x >= 100)/len(acpl)))
rep("all", lambda p: True)
rep("pieces 11+", lambda p: p[2] >= 11)
rep("pieces 7-10", lambda p: 7 <= p[2] <= 10)
rep("pieces 4-6", lambda p: 4 <= p[2] <= 6)
rep("pieces 1-3", lambda p: 1 <= p[2] <= 3)
rep("queens on", lambda p: p[0] > 0)
rep("no queens", lambda p: p[0] == 0)
# agreement of move
agree = sum(1 for k in keys if S[k]["sage_move"] == T[k]["sage_move"]); print("same move", agree, len(keys))
print("depth sage", st.mean(S[k]["depth"] for k in keys), "taha", st.mean(T[k]["depth"] for k in keys))
print("---- direct comparison of search scores on identical positions")
import statistics
xs = [cl(T[k]["score"]) for k in keys]; ys = [cl(S[k]["score"]) for k in keys]
d = [y - x for x, y in zip(xs, ys)]
print("mean sage-taha", st.mean(d), "median", st.median(d), "mean|d|", st.mean(abs(v) for v in d))
mx, my = st.mean(xs), st.mean(ys)
slope = sum((x-mx)*(y-my) for x, y in zip(xs, ys)) / sum((x-mx)**2 for x in xs); print("slope sage~taha", slope, "corr", statistics.correlation(xs, ys))
sf = [cl(S[k]["sf_after"]) for k in keys]
print("corr sage~SF", statistics.correlation(ys, sf), "taha~SF(taha move)", statistics.correlation(xs, [cl(T[k]["sf_after"]) for k in keys]))
# slope vs SF
def slope_(a, b):
    ma, mb = st.mean(a), st.mean(b); return sum((x-ma)*(y-mb) for x, y in zip(a, b)) / sum((x-ma)**2 for x in a)
print("slope SF~sage_score", slope_(ys, sf), " SF~taha_score", slope_(xs, [cl(T[k]["sf_after"]) for k in keys]))
# bucket by taha score
for lo, hi in [(-1500,-300),(-300,-100),(-100,100),(100,300),(300,1500)]:
    idx = [i for i, x in enumerate(xs) if lo <= x < hi]
    if idx: print("taha score", lo, hi, len(idx), "mean sage-taha %+.0f" % st.mean(d[i] for i in idx), " SF(after) minus taha %+.0f" % st.mean(cl(T[keys[i]]["sf_after"]) - xs[i] for i in idx), " SF minus sage %+.0f" % st.mean(sf[i] - ys[i] for i in idx))

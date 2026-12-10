import json, csv, collections, statistics as st, chess
RE = json.load(open("replay_eval.json"))
G = json.load(open("pass1.json"))
gm = {(g["tag"], g["idx"]): g for g in G}
M = {(r["tag"], int(r["idx"])): r for r in csv.DictReader(open("mistakes.csv")) if r["kind"] in ("decisive","biggest_drop_no_single_decisive")}
dec = [r for r in RE if r["mode"] in ("normal","long")]
cl = lambda x: max(-1500, min(1500, x))
byk = collections.defaultdict(dict)
for r in dec: byk[(r["tag"], r["idx"])][r["mode"]] = r
n = 0; same_n = same_l = 0; lossN = []; lossL = []; best_n = best_l = 0; fixed_n = fixed_l = 0; dN=[];dL=[]; cnt=0
rows = []
for k, d in byk.items():
    if "normal" not in d or "long" not in d: continue
    mr = M[k]; pre = int(mr["pre_cp"]); post = int(mr["post_cp"]); played = mr["uci"]
    n += 1
    rn, rl = d["normal"], d["long"]
    same_n += rn["sage_move"] == played; same_l += rl["sage_move"] == played
    ln = pre - cl(rn["sf_after"]) if rn["sf_after"] is not None else None
    ll = pre - cl(rl["sf_after"]) if rl["sf_after"] is not None else None
    lossN.append(ln); lossL.append(ll)
    best_n += rn["sage_move"] == mr["sf_best"]; best_l += rl["sage_move"] == mr["sf_best"]
    dN.append(rn["depth"]); dL.append(rl["depth"])
    rows.append((k, mr["type"], mr["phase"], rn["sage_move"] == played, rl["sage_move"] == played, ln, ll, rn["score"], rl["score"], post, pre))
print("decisive positions replayed", n)
print("replay normal budget: repeats the blunder", same_n, "; =SF best", best_n, "; mean depth", st.mean(dN), "mean loss", st.mean(lossN), "median", st.median(lossN), "share loss>=100", sum(1 for x in lossN if x >= 100)/n)
print("replay long (~1s) budget: repeats blunder", same_l, "; =SF best", best_l, "; mean depth", st.mean(dL), "mean loss", st.mean(lossL), "median", st.median(lossL), "share loss>=100", sum(1 for x in lossL if x >= 100)/n)
# by type: long fix rate
bt = collections.defaultdict(lambda: [0, 0, 0, 0])
for k, t, ph, sn, sl, ln, ll, scn, scl, post, pre in rows:
    b = bt[t]; b[0] += 1; b[1] += (ln is not None and ln >= 100); b[2] += (ll is not None and ll >= 100); b[3] += sn
for t, b in sorted(bt.items()): print(t, "n", b[0], "normal still >=100 loss", b[1], "long still >=100", b[2], "repeated same move normal", b[3])
# Sage's own score at the decisive position vs SF
# score is sage's search score for the move chosen (its pov); compare vs SF after for same move
diffs = [(r[7] - cl(byk[r[0]]["normal"]["sf_after"])) for r in rows if r[7] is not None and byk[r[0]]["normal"]["sf_after"] is not None and r[3]]
print("when Sage repeats the blunder: Sage score - SF(after) mean", st.mean(diffs), "median", st.median(diffs), "n", len(diffs), "share Sage thinks >= -50:", sum(1 for r in rows if r[3] and r[7] is not None and r[7] >= -50)/max(1,len(diffs)))
bad = [r for r in rows if r[3] and r[7] is not None]
print("repeated blunders: sage score mean", st.mean(r[7] for r in bad), "SF post mean", st.mean(r[9] for r in bad), "SF pre mean", st.mean(r[10] for r in bad))
# eval bias (sample)
smp = [r for r in RE if r["mode"] == "sample" and r["sf_after"] is not None and r["score"] is not None and r["depth"] and r["depth"] > 1]
print("sample positions", len(smp))
def info(r):
    b = chess.Board(r["fen"])
    q = len(b.pieces(chess.QUEEN, True)) + len(b.pieces(chess.QUEEN, False))
    npm = sum(v*(len(b.pieces(p, True)) + len(b.pieces(p, False))) for p, v in ((2,3),(3,3),(4,5),(5,9)))
    pieces = sum(len(b.pieces(p, c)) for p in (2,3,4,5) for c in (True, False))
    return q, npm, pieces
err = collections.defaultdict(list)
for r in smp:
    q, npm, pieces = info(r)
    e = cl(r["score"]) - cl(r["sf_after"])    # sage's belief about its chosen move minus SF verdict of that move
    ph = "queens" if q else "no-queens"
    err[("phase", "endgame" if (q == 0 or npm <= 13) else "middle/open")].append(e)
    err[("queens", ph)].append(e)
    sc = r["score"]
    err[("sage_score", "<-300" if sc < -300 else "-300..-100" if sc < -100 else "-100..100" if sc <= 100 else "100..300" if sc <= 300 else ">300")].append(e)
    err[("pieces", "0 (pawn)" if pieces == 0 else "1-3" if pieces <= 3 else "4-6" if pieces <= 6 else "7-10" if pieces <= 10 else "11+")].append(e)
    err[("all", "all")].append(e)
    err[("variant", r["tag"])].append(e)
for k, v in sorted(err.items()):
    print(k, len(v), "mean err", round(st.mean(v), 1), "median", st.median(v), "sd", round(st.pstdev(v), 1), "mean|err|", round(st.mean(abs(x) for x in v), 1), "share>=+100", round(sum(1 for x in v if x >= 100)/len(v), 3), "share<=-100", round(sum(1 for x in v if x <= -100)/len(v), 3))
# does Sage's replay move lose >=100 vs SF best (eval before)? per sample uses pass1 before
lossS = []
for r in RE:
    if r["mode"] != "sample": continue
    g = gm[(r["tag"], r["idx"] - 100000)]; m = g["moves"][r["i"]]
    if r["sf_after"] is None: continue
    lossS.append(max(0, m["before"] - cl(r["sf_after"])) if abs(m["before"]) <= 500 else None)
lossS = [x for x in lossS if x is not None]
print("sample replay Sage move ACPL (d16, |eval|<=500):", st.mean(lossS), "share>=100", sum(1 for x in lossS if x >= 100)/len(lossS), len(lossS))
# sage score vs depth: ratio of repeated moves played in sample
same = sum(1 for r in RE if r["mode"] == "sample" and r["sage_move"] == r["played"]); tot = sum(1 for r in RE if r["mode"] == "sample")
print("sample: replay move == played move", same, tot)

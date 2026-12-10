import json, chess, collections, statistics as st
RE = json.load(open("replay_eval.json")); TE = json.load(open("treplay_eval.json"))
cl = lambda x: max(-1500, min(1500, x))
T = {(r["tag"], r["idx"], r["i"]): r for r in TE}
S = [r for r in RE if r["mode"] == "sample" and r["sf_after"] is not None and r["score"] is not None and (r["depth"] or 0) > 1]
def cfg(fen):
    b = chess.Board(fen)
    q = len(b.pieces(chess.QUEEN, True)) + len(b.pieces(chess.QUEEN, False))
    parts = []
    for c in (True, False):
        s = "".join(ch*len(b.pieces(p, c)) for p, ch in ((5,"Q"),(4,"R"),(3,"B"),(2,"N")))
        parts.append(s or "-")
    a, bb = sorted(parts)
    # opposite coloured bishops
    ocb = False
    wb = list(b.pieces(chess.BISHOP, True)); bbp = list(b.pieces(chess.BISHOP, False))
    if len(wb) == 1 and len(bbp) == 1 and (chess.square_file(wb[0]) + chess.square_rank(wb[0])) % 2 != (chess.square_file(bbp[0]) + chess.square_rank(bbp[0])) % 2: ocb = True
    return a + " v " + bb, ocb
agg = collections.defaultdict(list); tagg = collections.defaultdict(list)
for r in S:
    c, ocb = cfg(r["fen"]); e = cl(r["score"]) - cl(r["sf_after"])
    agg[c].append(e)
    if ocb: agg["OCB (1B v 1B opposite)"].append(e)
    k = (r["tag"], r["idx"], r["i"])
    if k in T and T[k]["sf_after"] is not None and T[k]["score"] is not None:
        tagg[c].append(cl(T[k]["score"]) - cl(T[k]["sf_after"]))
        if ocb: tagg["OCB (1B v 1B opposite)"].append(cl(T[k]["score"]) - cl(T[k]["sf_after"]))
print("config n mean_err mean|err| share>=100 | taha n mean_err mean|err|")
for c, v in sorted(agg.items(), key=lambda x: -len(x[1]))[:22]:
    t = tagg.get(c, [])
    print(f"{c:22s} {len(v):5d} {st.mean(v):+7.1f} {st.mean(abs(x) for x in v):6.1f} {sum(1 for x in v if x>=100)/len(v):.2f} | {len(t):4d} {st.mean(t) if t else float('nan'):+7.1f} {st.mean(abs(x) for x in t) if t else float('nan'):6.1f}")
# worst optimistic positions
worst = sorted([(cl(r["score"]) - cl(r["sf_after"]), r) for r in S if r["score"] > 150], key=lambda x: -x[0])[:12]
for e, r in worst:
    print(round(e), r["score"], r["sf_after"], r["tag"], r["idx"], r["fen"], r["sage_move"])

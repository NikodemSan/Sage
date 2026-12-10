import csv, chess, collections
R = [r for r in csv.DictReader(open("mistakes.csv")) if r["kind"] in ("decisive","biggest_drop_no_single_decisive")]
N = {1:"P",2:"N",3:"B",4:"R",5:"Q",6:"K"}
c = collections.Counter(); cb = collections.Counter(); cap = collections.Counter(); samepiece=collections.Counter()
endtype = collections.Counter(); bytype = collections.defaultdict(collections.Counter)
for r in R:
    b = chess.Board(r["fen"]); mv = chess.Move.from_uci(r["uci"])
    pt = b.piece_type_at(mv.from_square)
    c[N[pt]] += 1
    bytype[r["type"]][N[pt]] += 1
    cap["capture" if b.is_capture(mv) else "check" if b.gives_check(mv) else "quiet"] += 1
    if r["sf_best"]:
        bm = chess.Move.from_uci(r["sf_best"]); cb[N[b.piece_type_at(bm.from_square)]] += 1
        samepiece["same piece" if bm.from_square==mv.from_square else "diff piece"] += 1
    if r["phase"]=="endgame":
        pcs = []
        for p in (2,3,4,5):
            n = len(b.pieces(p, True)) + len(b.pieces(p, False))
            if n: pcs.append(f"{n}{N[p]}")
        endtype[" ".join(pcs)] += 1
print("sage moved piece", c.most_common()); print("sf best piece", cb.most_common()); print(cap); print(samepiece)
print(endtype.most_common(15))
for t, v in bytype.items(): print(t, v.most_common(4))
# for hanging: what was lost

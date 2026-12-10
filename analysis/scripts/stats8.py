import json, csv, chess, collections, statistics as st
VAL = {1:100, 2:320, 3:330, 4:500, 5:900, 6:0}
def mat(b):  # white pov
    return sum(VAL[p]*(len(b.pieces(p, True))-len(b.pieces(p, False))) for p in VAL)
def qs(b, alpha, beta, depth=8):
    s = mat(b) * (1 if b.turn else -1)
    if depth == 0: return s
    if s >= beta: return s
    alpha = max(alpha, s)
    best = s
    for m in sorted([m for m in b.legal_moves if b.is_capture(m)], key=lambda m: -VAL.get(b.piece_type_at(m.to_square) or 1, 100)):
        b.push(m); v = -qs(b, -beta, -alpha, depth-1); b.pop()
        if v > best: best = v
        if v > alpha: alpha = v
        if alpha >= beta: break
    return best
R = [r for r in csv.DictReader(open("mistakes.csv")) if r["kind"] in ("decisive","biggest_drop_no_single_decisive") and r["type"] == "tactical:hangs_material"]
res = collections.Counter(); depthhist = collections.Counter(); ex = []
for r in R:
    b = chess.Board(r["fen"]); mv = chess.Move.from_uci(r["uci"]); mover = b.turn
    m0 = mat(b) * (1 if mover else -1)
    b.push(mv)
    # static capture-only outcome for opponent to move: opp value from its pov
    v = qs(b, -10000, 10000)   # opp pov after captures only
    sage_after = -v            # sage pov material after capture sequence
    loss_static = m0 - sage_after
    # compare vs the SF PV reply
    pv = r["post_pv"].split()
    first_cap = False
    if pv:
        m1 = chess.Move.from_uci(pv[0]); first_cap = b.is_capture(m1)
    # depth when material loss first appears in PV
    bb = chess.Board(b.fen()); k = None
    for i, u in enumerate(pv):
        bb.push_uci(u)
        if (mat(bb) * (1 if mover else -1)) - m0 <= -150 and i % 2 == 1 or (i % 2 == 0 and (mat(bb) * (1 if mover else -1)) - m0 <= -150 and False):
            k = i + 1; break
    if loss_static >= 150: res["immediate_capture_wins_material (static, captures only)"] += 1
    elif first_cap: res["opp first move a capture but not static win"] += 1
    else: res["quiet/forcing refutation (not a plain capture)"] += 1
    depthhist[k] += 1
    if loss_static >= 150 and len(ex) < 10: ex.append((r["tag"], r["idx"], r["ply"], r["move"], loss_static, r["fen"], r["post_pv"]))
print(len(R), res); print(sorted(depthhist.items(), key=lambda x: (x[0] is None, x[0])))
for e in ex: print(e)

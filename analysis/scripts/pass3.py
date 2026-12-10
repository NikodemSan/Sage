#!/usr/bin/env python3
"""Pass 3: classify mistakes. Inputs ~/analysis/{pass1,deep}.json (+replay.json optional). Outputs mistakes.csv, summary.json"""
import json, os, sys, csv, collections, statistics as st, chess
HOME = os.environ.get("AHOME", os.path.expanduser("~/analysis"))
G = json.load(open(f"{HOME}/pass1.json"))
D = json.load(open(f"{HOME}/deep.json"))
Dk = {(d["tag"], d["idx"], d["i"]): d for d in D}
PVAL = {chess.PAWN: 100, chess.KNIGHT: 320, chess.BISHOP: 330, chess.ROOK: 500, chess.QUEEN: 900, chess.KING: 0}
CL = 1500
def cl(x): return max(-CL, min(CL, x))

def material(b, color):   # color pov
    s = 0
    for p, v in PVAL.items():
        s += v * (len(b.pieces(p, color)) - len(b.pieces(p, not color)))
    return s

def play_pv(fen, moves, n):
    b = chess.Board(fen)
    for u in moves[:n]:
        try: b.push_uci(u)
        except Exception: break
    return b

def passed_pawns(b, color):
    res = []
    for sq in b.pieces(chess.PAWN, color):
        f = chess.square_file(sq); r = chess.square_rank(sq)
        blocked = False
        for sq2 in b.pieces(chess.PAWN, not color):
            f2 = chess.square_file(sq2); r2 = chess.square_rank(sq2)
            if abs(f2 - f) <= 1 and ((r2 > r) if color else (r2 < r)): blocked = True; break
        if not blocked:
            rel = r if color else 7 - r
            res.append((sq, rel))
    return res

def n_pieces(b):
    return sum(len(b.pieces(p, c)) for p in (chess.KNIGHT, chess.BISHOP, chess.ROOK, chess.QUEEN) for c in (True, False))

def classify(m, d, sage_white):
    """m: move dict (pass1), d: deep record. returns dict of labels"""
    fen = m["fen"]; mover = m["mover_white"]
    b0 = chess.Board(fen)
    mv = chess.Move.from_uci(m["move"])
    pre_pv = d["pre_pv"]; post_pv = d["post_pv"]
    mat0 = material(b0, mover)
    # material swing vs best line
    diffs = []
    for N in (2, 4, 6):
        if len(pre_pv) >= N and len(post_pv) >= N - 1:
            bp = play_pv(fen, pre_pv, N)
            bq = chess.Board(fen); bq.push(mv)
            for u in post_pv[:N - 1]:
                try: bq.push_uci(u)
                except Exception: break
            diffs.append(material(bq, mover) - material(bp, mover))
    swing = min(diffs) if diffs else 0
    best_forcing = False
    if pre_pv:
        bm = chess.Move.from_uci(pre_pv[0])
        best_forcing = b0.is_capture(bm) or b0.gives_check(bm) or bm.promotion is not None
    played_forcing = b0.is_capture(mv) or b0.gives_check(mv) or mv.promotion is not None
    loss = d["pre_cp"] - d["post_cp"]
    mated = d["post_cp"] <= -9000 or (d.get("post_mate") is not None and d["post_mate"] < 0)
    hangs = swing <= -150
    missed = best_forcing and (not played_forcing) and loss >= 150
    # position after the move + opp pv
    bq = chess.Board(fen); bq.push(mv)
    b4 = play_pv(bq.fen(), post_pv, 4); b6 = play_pv(bq.fen(), post_pv, 6)
    opp = not mover
    pp_before = {sq for sq, r in passed_pawns(b0, opp) if r >= 4}
    pp_after = [(sq, r) for sq, r in passed_pawns(b6, opp)]
    pp_flag = any(r >= 5 and sq not in pp_before for sq, r in pp_after) or any(r >= 6 for sq, r in pp_after) and not any(r >= 6 for sq, r in passed_pawns(b0, opp))
    promo = any(len(u) == 5 for u in post_pv[:8])
    checks = 0; bb = chess.Board(bq.fen())
    for u in post_pv[:4]:
        try:
            mm = chess.Move.from_uci(u); 
            if bb.gives_check(mm): checks += 1
            bb.push(mm)
        except Exception: break
    # king safety proxy
    ksq = b0.king(mover)
    pc = b0.piece_type_at(mv.from_square)
    near_king = chess.square_distance(mv.from_square, ksq) <= 2
    castled_like = chess.square_file(ksq) in (0, 1, 2, 6, 7) and chess.square_rank(ksq) == (0 if mover else 7)
    ks = (m["q"] >= 1 and m["npm"] > 13) and ((pc == chess.KING and not b0.is_castling(mv)) or (pc == chess.PAWN and near_king and castled_like) or checks >= 2)
    queens_trade = (m["q"] > 0) and (len(b4.pieces(chess.QUEEN, True)) + len(b4.pieces(chess.QUEEN, False)) == 0)
    npieces = n_pieces(b0)
    pawn_end = npieces == 0
    # primary type
    if mated: t = "tactical:mate"
    elif hangs: t = "tactical:hangs_material"
    elif missed: t = "tactical:missed_forcing_move"
    elif pawn_end: t = "pawn_endgame"
    elif ks: t = "king_safety"
    elif pp_flag or promo: t = "passed_pawn"
    elif m["phase"] == "endgame" and d["pre_cp"] >= 150: t = "endgame_conversion"
    elif m["phase"] == "endgame": t = "endgame_defence_drift"
    elif queens_trade: t = "positional:queen_trade_into_worse"
    else: t = "positional:eval_drift"
    return dict(type=t, swing=swing, best_forcing=int(best_forcing), played_forcing=int(played_forcing), checks4=checks, pp_flag=int(pp_flag or promo),
                ks_flag=int(ks), queens_trade=int(queens_trade), npieces=npieces, mat0=mat0, mated=int(mated))

rows = []
games_summary = []
for g in G:
    tag, idx = g["tag"], g["idx"]
    lost = g["sage_score"] == 0
    ms = g["moves"]
    sage_moves = [m for m in ms if m["sage"]]
    # lost-from ply (d16): first Sage ply after which d16 eval (sage pov) stays <= -150
    lost_from = None
    for m in reversed(sage_moves):
        if m["before"] > -150: break
        lost_from = m["ply"]
    maxadv = max([m["before"] for m in sage_moves] + [0])
    first_dec = None; biggest = None
    for m in ms:
        d = Dk.get((tag, idx, m["i"]))
        if not d or not m["sage"]: continue
        loss = d["pre_cp"] - d["post_cp"]
        pre = cl(d["pre_cp"]); post = cl(d["post_cp"])
        loss = pre - post
        d["_loss"] = loss; d["_pre"] = pre; d["_post"] = post
        if biggest is None or loss > biggest[1]: biggest = (m, loss, d)
        if first_dec is None and lost and loss >= 100 and post <= -100: first_dec = (m, loss, d)
    gs = dict(tag=tag, idx=idx, sage_score=g["sage_score"], nply=g["nply"], term=g["term"], max_adv=maxadv, lost_from=lost_from, sage_white=g["sage_white"])
    games_summary.append(gs)
    if lost:
        pick = first_dec or biggest
        if pick:
            m, loss, d = pick
            c = classify(m, d, g["sage_white"])
            kind = "decisive" if first_dec else "biggest_drop_no_single_decisive"
            rows.append(dict(tag=tag, idx=idx, who="sage", kind=kind, ply=m["ply"], phase=m["phase"], q=m["q"], npm=m["npm"], fen=m["fen"], move=m["san"], uci=m["move"],
                             sf_best=(d["pre_pv"][0] if d["pre_pv"] else ""), pre_cp=d["_pre"], post_cp=d["_post"], loss=loss, clock=round(m["clock"], 2), time_spent=m["t"],
                             pre_pv=" ".join(d["pre_pv"][:6]), post_pv=" ".join(d["post_pv"][:6]), lost_from_ply=lost_from, nply=g["nply"], **c))
        # biggest drop separately if different
        if biggest and (not first_dec or biggest[0]["i"] != first_dec[0]["i"]):
            m, loss, d = biggest
            c = classify(m, d, g["sage_white"])
            rows.append(dict(tag=tag, idx=idx, who="sage", kind="biggest_drop", ply=m["ply"], phase=m["phase"], q=m["q"], npm=m["npm"], fen=m["fen"], move=m["san"], uci=m["move"],
                             sf_best=(d["pre_pv"][0] if d["pre_pv"] else ""), pre_cp=d["_pre"], post_cp=d["_post"], loss=loss, clock=round(m["clock"], 2), time_spent=m["t"],
                             pre_pv=" ".join(d["pre_pv"][:6]), post_pv=" ".join(d["post_pv"][:6]), lost_from_ply=lost_from, nply=g["nply"], **c))
    else:
        # draws: first Sage move from >=150 to <=50 ; taha mistakes in non-loss games
        for m in ms:
            d = Dk.get((tag, idx, m["i"]))
            if not d: continue
            pre = cl(d["pre_cp"]); post = cl(d["post_cp"]); loss = pre - post
            if m["sage"] and g["sage_score"] == 0.5 and pre >= 150 and loss >= 100:
                c = classify(m, d, g["sage_white"])
                rows.append(dict(tag=tag, idx=idx, who="sage", kind="draw_blown_advantage", ply=m["ply"], phase=m["phase"], q=m["q"], npm=m["npm"], fen=m["fen"], move=m["san"], uci=m["move"],
                                 sf_best=(d["pre_pv"][0] if d["pre_pv"] else ""), pre_cp=pre, post_cp=post, loss=loss, clock=round(m["clock"], 2), time_spent=m["t"],
                                 pre_pv=" ".join(d["pre_pv"][:6]), post_pv=" ".join(d["post_pv"][:6]), lost_from_ply=None, nply=g["nply"], **c))
            if (not m["sage"]) and loss >= 150:
                c = classify(m, d, g["sage_white"])
                rows.append(dict(tag=tag, idx=idx, who="taha", kind="taha_mistake_in_sage_%s" % ("win" if g["sage_score"] == 1 else "draw"), ply=m["ply"], phase=m["phase"], q=m["q"], npm=m["npm"], fen=m["fen"], move=m["san"], uci=m["move"],
                                 sf_best=(d["pre_pv"][0] if d["pre_pv"] else ""), pre_cp=pre, post_cp=post, loss=loss, clock=round(m["clock"], 2), time_spent=m["t"],
                                 pre_pv=" ".join(d["pre_pv"][:6]), post_pv=" ".join(d["post_pv"][:6]), lost_from_ply=None, nply=g["nply"], **c))
json.dump(games_summary, open(f"{HOME}/games_summary.json", "w"))
if rows:
    with open(f"{HOME}/mistakes.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys())); w.writeheader()
        for r in rows: w.writerow(r)
print(len(rows), "rows;", collections.Counter(r["kind"] for r in rows))

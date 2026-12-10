#!/usr/bin/env python3
"""Pass 1: per-move loss table from the depth-16 Stockfish game files. Writes ~/analysis/pass1.json (candidates + per-move rows)."""
import json, glob, os, sys, chess
HOME = os.path.expanduser("~/analysis")
CL = 1500
def clamp(x): return max(-CL, min(CL, x))
PV = {chess.PAWN: 100, chess.KNIGHT: 320, chess.BISHOP: 330, chess.ROOK: 500, chess.QUEEN: 900}

def phase_info(fen):
    b = chess.Board(fen)
    q = len(b.pieces(chess.QUEEN, True)) + len(b.pieces(chess.QUEEN, False))
    npm = 0
    for c in (True, False):
        npm += 3*len(b.pieces(chess.KNIGHT, c)) + 3*len(b.pieces(chess.BISHOP, c)) + 5*len(b.pieces(chess.ROOK, c)) + 9*len(b.pieces(chess.QUEEN, c))
    return q, npm

def phase_of(ply, q, npm):
    if q == 0 or npm <= 13: return "endgame"
    if ply <= 20: return "opening"
    return "middlegame"

def load_games():
    out = []
    for fn in sorted(glob.glob(f"{HOME}/out/*.json")):
        g = json.load(open(fn)); out.append(g)
    return out

def process(g):
    h = g["headers"]; rows = g["rows"]
    sage_white = h["White"].startswith("Sage_eng")
    res = h["Result"]; sw = {"1-0": 1, "0-1": 0, "1/2-1/2": .5}[res]
    sage_score = sw if sage_white else 1 - sw
    n = len(rows)
    cps = [r["cp"] for r in rows] + [g["final"]["cp"]]
    # clocks
    spent = {True: 0.0, False: 0.0}; made = {True: 0, False: 0}
    for r in rows:
        c = r["turn"]
        r["clock"] = 10 + 0.1 * made[c] - spent[c]
        spent[c] += r["t"] or 0; made[c] += 1
    moves = []
    for i, r in enumerate(rows):
        is_sage = (r["turn"] == sage_white)
        s = 1 if r["turn"] else -1   # mover pov
        before = clamp(s * cps[i]); after = clamp(s * cps[i + 1])
        q, npm = phase_info(r["fen"])
        moves.append(dict(i=i, ply=r["ply"], sage=is_sage, mover_white=r["turn"], before=before, after=after, loss=before - after,
                          q=q, npm=npm, phase=phase_of(r["ply"], q, npm), t=r["t"], clock=r["clock"], move=r["move"], san=r["san"],
                          best=r["best"], fen=r["fen"], rawmate_before=r["mate"]))
    term = "mate" if "mates" in (rows[-1]["cmt"] or "") else ("3fold" if "3-fold" in (rows[-1]["cmt"] or "") else
           "50move" if "fifty" in (rows[-1]["cmt"] or "") else "insuff" if "insufficient" in (rows[-1]["cmt"] or "") else
           "stalemate" if "stalemate" in (rows[-1]["cmt"] or "") else "other:" + (rows[-1]["cmt"] or ""))
    return dict(tag=g["tag"], idx=g["idx"], sage_white=sage_white, sage_score=sage_score, nply=n, term=term, moves=moves,
                start_fen=h.get("FEN"))

if __name__ == "__main__":
    games = [process(g) for g in load_games()]
    json.dump(games, open(f"{HOME}/pass1.json", "w"))
    print(len(games), "games processed")

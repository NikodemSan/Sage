#!/usr/bin/env python3
"""Pass 2: depth-N re-analysis (with PV) of candidate mistakes. usage: deep.py WORKERS DEPTH. Reads pass1.json, writes deep.json."""
import json, os, sys, chess, chess.engine, multiprocessing as mp
HOME = os.path.expanduser("~/analysis")
SF = f"{HOME}/stockfish/stockfish-linux-x86-64-universal"
DEPTH = int(sys.argv[2]) if len(sys.argv) > 2 else 20
CL = 1500
def candidates(G):
    c = []
    for g in G:
        lost = g["sage_score"] == 0
        for m in g["moves"]:
            if m["sage"]:
                if (lost and m["loss"] >= 70) or (not lost and m["loss"] >= 70 and m["before"] >= 100):
                    c.append((g["tag"], g["idx"], m["i"], m["fen"], m["move"], "sage"))
            else:
                if g["sage_score"] > 0 and m["loss"] >= 100:
                    c.append((g["tag"], g["idx"], m["i"], m["fen"], m["move"], "taha"))
    return c
_e = None
def init():
    global _e
    _e = chess.engine.SimpleEngine.popen_uci(SF); _e.configure({"Threads": 1, "Hash": 128})
def an(b):
    if b.is_checkmate(): return dict(cp=-10000, pv=[], best=None)   # side to move mated
    if b.is_game_over(): return dict(cp=0, pv=[], best=None)
    i = _e.analyse(b, chess.engine.Limit(depth=DEPTH))
    pv = [m.uci() for m in i.get("pv", [])[:10]]
    return dict(cp=i["score"].pov(b.turn).score(mate_score=10000), pv=pv, best=pv[0] if pv else None, mate=i["score"].pov(b.turn).mate())
def work(c):
    tag, idx, i, fen, mv, who = c
    b = chess.Board(fen)
    pre = an(b)
    b.push_uci(mv)
    post = an(b)   # side to move = opponent of mover
    return dict(tag=tag, idx=idx, i=i, who=who, fen=fen, move=mv, pre_cp=pre["cp"], pre_pv=pre["pv"], pre_mate=pre.get("mate"),
                post_cp=-post["cp"], post_pv=post["pv"], post_mate=post.get("mate"))
if __name__ == "__main__":
    G = json.load(open(f"{HOME}/pass1.json"))
    C = candidates(G); print(len(C), "candidates", flush=True)
    out = []
    with mp.Pool(min(int(sys.argv[1]), 6), initializer=init) as p:
        for k, r in enumerate(p.imap_unordered(work, C, chunksize=4)):
            out.append(r)
            if k % 200 == 0: print(k, flush=True)
    json.dump(out, open(f"{HOME}/deep.json", "w"))

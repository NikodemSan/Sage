#!/usr/bin/env python3
"""Run Stockfish (Threads=1) over every position of Sage-vs-taha_v9 games. Resumable; one JSON per game.
usage: sf_analyze.py WORKERS DEPTH  (reads ~/analysis/pgn/*.pgn, writes ~/analysis/out/<tag>_<idx>.json)"""
import chess, chess.pgn, chess.engine, json, os, re, sys, glob, multiprocessing as mp
HOME = os.path.expanduser("~/analysis")
SF = f"{HOME}/stockfish/stockfish-linux-x86-64-universal"
OUT = f"{HOME}/out"; os.makedirs(OUT, exist_ok=True)
DEPTH = int(sys.argv[2]) if len(sys.argv) > 2 else 16

def games_index():
    jobs = []
    for f in sorted(glob.glob(f"{HOME}/pgn/*.pgn")):
        tag = os.path.basename(f).replace("cloud_", "").replace("_vs_taha.pgn", "")
        with open(f) as fh:
            i = 0
            while True:
                h = chess.pgn.read_headers(fh)
                if h is None: break
                sage_white = h["White"].startswith("Sage_eng")
                r = h["Result"]
                sage_score = {"1-0": 1, "0-1": 0, "1/2-1/2": .5}.get(r, .5)
                if not sage_white: sage_score = 1 - sage_score
                jobs.append((tag, i, sage_score)); i += 1
    # losses first, then draws, then wins
    jobs.sort(key=lambda j: (j[2], j[0], j[1]))
    return jobs

def load_game(tag, idx):
    with open(f"{HOME}/pgn/cloud_{tag}_vs_taha.pgn") as fh:
        for _ in range(idx): chess.pgn.read_game  # placeholder (skipped below)
    return None

_eng = None
def init():
    global _eng
    _eng = chess.engine.SimpleEngine.popen_uci(SF)
    _eng.configure({"Threads": 1, "Hash": 128})

def ev(board):
    if board.is_checkmate(): return -10000 if board.turn else 10000, 0, None, None   # side to move is mated
    if board.is_stalemate() or board.is_insufficient_material(): return 0, 0, None, None
    info = _eng.analyse(board, chess.engine.Limit(depth=DEPTH))
    sc = info["score"].white()
    pv = info.get("pv", [])
    return sc.score(mate_score=10000), (sc.mate() if sc.is_mate() else 0), (pv[0].uci() if pv else None), info.get("nodes")

def work(job):
    tag, idx, _ = job
    fn = f"{OUT}/{tag}_{idx}.json"
    if os.path.exists(fn): return fn
    with open(f"{HOME}/pgn/cloud_{tag}_vs_taha.pgn") as fh:
        for _ in range(idx + 1):
            g = chess.pgn.read_game(fh)
    b = g.board()
    rows = []
    cp, mate, best, nodes = ev(b)
    node = g
    ply = 0
    for node in g.mainline():
        mv = node.move
        clk = re.search(r"([\d.]+)s", node.comment or "")
        rows.append(dict(ply=ply + 1, fen=b.fen(), move=mv.uci(), san=b.san(mv), turn=b.turn, cp=cp, mate=mate, best=best,
                         t=float(clk.group(1)) if clk else None, cmt=node.comment))
        b.push(mv); ply += 1
        cp, mate, best, nodes = ev(b)
    final = dict(cp=cp, mate=mate, fen=b.fen())
    hd = dict(g.headers)
    json.dump(dict(tag=tag, idx=idx, headers=hd, rows=rows, final=final), open(fn + ".tmp", "w"))
    os.rename(fn + ".tmp", fn)
    return fn

if __name__ == "__main__":
    nw = int(sys.argv[1]) if len(sys.argv) > 1 else 6
    jobs = games_index()
    print(len(jobs), "games", flush=True)
    with mp.Pool(min(nw, 6), initializer=init) as p:
        for k, fn in enumerate(p.imap_unordered(work, jobs, chunksize=1)):
            if k % 20 == 0: print(k, fn, flush=True)

import json, glob, os, sys, chess, chess.engine, multiprocessing as mp
HOME = os.path.expanduser("~/analysis")
SF = f"{HOME}/stockfish/stockfish-linux-x86-64-universal"
_e = None
def init():
    global _e
    _e = chess.engine.SimpleEngine.popen_uci(SF); _e.configure({"Threads": 1, "Hash": 64})
def ev(b):
    if b.is_checkmate(): return 10000   # side to move mated -> from mover's pov +10000 (caller handles)
    if b.is_game_over(): return 0
    i = _e.analyse(b, chess.engine.Limit(depth=16))
    return i["score"].pov(b.turn).score(mate_score=10000)
def work(r):
    b = chess.Board(r["fen"])
    try: b.push_uci(r["sage_move"])
    except Exception: return dict(r, sf_after=None)
    if b.is_checkmate(): return dict(r, sf_after=10000)
    r = dict(r); r["sf_after"] = -ev(b)     # from Sage (mover) pov
    return r
if __name__ == "__main__":
    recs = []
    for f in sorted(glob.glob(f"{HOME}/replay/*.json")): recs += json.load(open(f))
    print(len(recs), flush=True)
    with mp.Pool(6, initializer=init) as p: out = p.map(work, recs, chunksize=20)
    json.dump(out, open(f"{HOME}/replay_eval.json", "w"))

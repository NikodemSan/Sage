#!/usr/bin/env python3
"""UCI wrapper around the Python Sage engine (agent.get_move).
Env: SAGE_REAL_INC=0 -> keep agent's hard-coded 500ms increment assumption in zengine.budget
     (default: patch budget() to use the real increment from the go command)."""
import os, sys
# usage: sage_py_uci.py [agent_dir]   (default: repo root; or env SAGE_DIR)
ROOT = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.environ.get(
    "SAGE_DIR", os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
import tempfile, atexit, shutil   # fresh numba cache per process (platform has none); SAGE_NUMBA_CACHE=keep to skip
if os.environ.get("SAGE_NUMBA_CACHE") != "keep":
    _cd = tempfile.mkdtemp(prefix="sage_numba_"); os.environ["NUMBA_CACHE_DIR"] = _cd
    atexit.register(shutil.rmtree, _cd, True)
sys.path.insert(0, ROOT); os.chdir(ROOT)
import chess
_out = sys.stdout
sys.stdout = sys.stderr          # keep engine prints off the UCI channel
import agent
HAS_ENGINE = hasattr(agent, 'ENGINE')
if HAS_ENGINE: import zengine
sys.stdout = _out
REAL_INC = os.environ.get("SAGE_REAL_INC", "1") != "0"
_inc = [500]
if REAL_INC and HAS_ENGINE:
    _orig = zengine.budget
    zengine.budget = lambda tl, inc=500, ply=0: _orig(tl, _inc[0], ply)

def send(s): print(s, flush=True)

def parse_position(toks):
    if toks[0] == "startpos":
        b = chess.Board(); rest = toks[1:]
    else:
        i = toks.index("moves") if "moves" in toks else len(toks)
        b = chess.Board(" ".join(toks[1:i])); rest = toks[i:]
    if rest and rest[0] == "moves":
        for m in rest[1:]: b.push_uci(m)
    return b

def main():
    board = chess.Board()
    for line in sys.stdin:
        t = line.split()
        if not t: continue
        c = t[0]
        if c == "uci":
            send("id name SagePy"); send("id author Sage"); send("uciok")
        elif c == "isready": send("readyok")
        elif c == "ucinewgame":
            if HAS_ENGINE: agent.ENGINE.new_game()
            elif hasattr(agent, "reset_game"): agent.reset_game(_inc[0] if REAL_INC and _inc[0] else 500)
        elif c == "position": board = parse_position(t[1:])
        elif c == "go":
            a = {}
            for k in ("wtime", "btime", "winc", "binc", "movetime"):
                if k in t: a[k] = int(t[t.index(k) + 1])
            us = "wtime" if board.turn else "btime"
            ui = "winc" if board.turn else "binc"
            if "movetime" in a: tl = a["movetime"] * 40  # budget assumes ~40 moves left
            else: tl = a.get(us, 60000)
            _inc[0] = a.get(ui, 0) if "movetime" not in a else 0
            if not HAS_ENGINE and REAL_INC and hasattr(agent, "_increment_ms"): agent._increment_ms = _inc[0]
            mv = agent.get_move(board.fen(), tl)
            i = getattr(agent.ENGINE, "last_info", {}) if HAS_ENGINE else {}
            if i.get("score_cp") is not None:
                v = int(i["score_cp"])
                sc = f"mate {(30000-abs(v)+1)//2*(1 if v>0 else -1)}" if abs(v) > 29000 else f"cp {v}"
                send(f"info depth {max(1,i.get('depth',1))} score {sc} nodes {i.get('stats',{}).get('nodes',0)} pv {mv}")
            send("bestmove " + mv)
        elif c == "quit": break

if __name__ == "__main__": main()

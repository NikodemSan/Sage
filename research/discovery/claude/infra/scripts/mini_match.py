#!/usr/bin/env python3
"""Tiny referee: plays game pairs between two engines with a real clock, python-chess only.

Engine specs:
  agent:<dir>[:python]   competition-faithful: a child process imports <dir>/agent.py and is called
                         as get_move(fen, time_left_ms) over a pipe (no UCI translation at all).
  uci:<cmd ...>          any UCI engine via chess.engine (e.g. the claude-refined sage_py_uci.py).

usage: mini_match.py E1 E2 --tc 6+0.05 --pairs 1 [--book file.epd] [--seed 1]
Clock rules mimic the competition: time_left_ms is passed before each move, the wall time of the
call (including pipe latency) is deducted, then the increment is added; <=0 ms is a loss on time.
"""
import argparse, json, os, random, subprocess, sys, time
import chess, chess.engine, chess.pgn

CHILD = r'''
import os, sys, json
sys.path.insert(0, sys.argv[1]); os.chdir(sys.argv[1])
out = sys.stdout; sys.stdout = sys.stderr
import agent
out.write("ready\n"); out.flush()
for line in sys.stdin:
    fen, tl = line.rstrip("\n").split("|")
    out.write(agent.get_move(fen, int(tl)) + "\n"); out.flush()
'''

class AgentEngine:
    """One process per game, exactly like the competition (fresh init every game)."""
    def __init__(self, spec):
        parts = spec.split(":")
        self.dir = os.path.abspath(parts[1]); self.py = parts[2] if len(parts) > 2 else sys.executable
        self.name = "agent:" + os.path.basename(self.dir)
    def new_game(self):
        t = time.time()
        self.p = subprocess.Popen([self.py, "-c", CHILD, self.dir], stdin=subprocess.PIPE,
                                  stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, bufsize=1)
        assert self.p.stdout.readline().strip() == "ready"
        return time.time() - t
    def move(self, board, my_ms, opp_ms, inc_ms):
        self.p.stdin.write(f"{board.fen()}|{int(my_ms)}\n"); self.p.stdin.flush()
        return chess.Move.from_uci(self.p.stdout.readline().strip())
    def end_game(self):
        self.p.stdin.close(); self.p.wait(10)

class UciEngine:
    def __init__(self, spec):
        self.cmd = spec[4:].split(); self.name = "uci:" + os.path.basename(self.cmd[-1]); self.e = None
    def new_game(self):
        t = time.time()
        if self.e is None:
            self.e = chess.engine.SimpleEngine.popen_uci(self.cmd, timeout=180, stderr=subprocess.DEVNULL)
        self.game = object()  # new game id -> python-chess sends ucinewgame
        return time.time() - t
    def move(self, board, my_ms, opp_ms, inc_ms):
        w, b = (my_ms, opp_ms) if board.turn else (opp_ms, my_ms)
        lim = chess.engine.Limit(white_clock=w / 1000, black_clock=b / 1000,
                                 white_inc=inc_ms / 1000, black_inc=inc_ms / 1000)
        return self.e.play(board, lim, game=self.game).move
    def end_game(self): pass
    def close(self):
        if self.e: self.e.quit()

def make(spec): return AgentEngine(spec) if spec.startswith("agent:") else UciEngine(spec)

def play(white, black, start_fen, base_ms, inc_ms, max_plies=400):
    board = chess.Board(start_fen)
    eng = {chess.WHITE: white, chess.BLACK: black}
    clock = {chess.WHITE: base_ms, chess.BLACK: base_ms}
    inits = [white.new_game(), black.new_game()]
    reason, result, maxthink = None, None, 0.0
    while not board.is_game_over(claim_draw=True) and board.ply() < max_plies:
        side = board.turn
        t = time.perf_counter()
        mv = eng[side].move(board, clock[side], clock[not side], inc_ms)
        dt = (time.perf_counter() - t) * 1000
        maxthink = max(maxthink, dt)
        clock[side] -= dt
        if clock[side] <= 0: reason, result = "time forfeit", ("0-1" if side else "1-0"); break
        if mv not in board.legal_moves: reason, result = f"illegal {mv}", ("0-1" if side else "1-0"); break
        clock[side] += inc_ms
        board.push(mv)
    for e in (white, black): e.end_game()
    if result is None:
        o = board.outcome(claim_draw=True)
        result, reason = (o.result(), o.termination.name) if o else ("1/2-1/2", "maxplies")
    return result, reason, board, inits, clock, maxthink

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("e1"); ap.add_argument("e2")
    ap.add_argument("--tc", default="6+0.05"); ap.add_argument("--pairs", type=int, default=1)
    ap.add_argument("--book"); ap.add_argument("--seed", type=int, default=1); ap.add_argument("--pgn")
    a = ap.parse_args()
    base, inc = (float(x) * 1000 for x in a.tc.split("+"))
    fens = [chess.STARTING_FEN]
    if a.book:
        rng = random.Random(a.seed)
        with open(a.book) as f: lines = [l for _, l in zip(range(200000), f)]
        fens = [" ".join(l.split()[:4]) + " 0 1" for l in rng.sample(lines, a.pairs)]
    E1, E2 = make(a.e1), make(a.e2)
    score = 0.0; n = 0
    pgn_out = open(a.pgn, "w") if a.pgn else None
    for i in range(a.pairs):
        for swap in (False, True):
            w, b = (E2, E1) if swap else (E1, E2)
            res, why, board, inits, clock, mx = play(w, b, fens[i % len(fens)], base, inc)
            s1 = {"1-0": 1, "0-1": 0}.get(res, 0.5); s1 = 1 - s1 if swap else s1
            score += s1; n += 1
            print(f"game {n}: {w.name}(W) vs {b.name}(B) {res} {why} plies={board.ply()} "
                  f"init={inits[0]:.1f}/{inits[1]:.1f}s clock_left={clock[True]/1000:.2f}/{clock[False]/1000:.2f}s max_think={mx:.0f}ms", flush=True)
            if pgn_out:
                g = chess.pgn.Game.from_board(board); g.headers.update(White=w.name, Black=b.name, Result=res, Termination=why)
                print(g, file=pgn_out, end="\n\n")
    print(f"{E1.name} vs {E2.name}: {score}/{n}")
    for e in (E1, E2):
        if hasattr(e, "close"): e.close()

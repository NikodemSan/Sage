#!/usr/bin/env python3
"""Deterministic Sage bench (analogue of Stockfish `bench`).

usage: bench.py [--root /path/to/Sage] [--depth 9] [--fens bench_fens.txt] [--json]

Imports the engine exactly as the competition does (`import agent`, i.e. including its warm-up
searches), then for every bench position: ENGINE.new_game(); ENGINE.search(fen, inf, inf,
max_depth=D). Time limits are effectively infinite, so the only stop condition is depth (or a
mate score at depth>=4), and the node count is a pure function of the code + weights + position
order. Prints per-position nodes/move, the total-node signature and NPS.
"""
import argparse, hashlib, json, os, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
ap = argparse.ArgumentParser()
ap.add_argument("--root", default="<repo>")
ap.add_argument("--depth", type=int, default=11)
ap.add_argument("--fens", default=os.path.join(HERE, "bench_fens.txt"))
ap.add_argument("--json", action="store_true")
ap.add_argument("-q", "--quiet", action="store_true")
a = ap.parse_args()

t0 = time.perf_counter()
sys.path.insert(0, os.path.abspath(a.root))
_out, sys.stdout = sys.stdout, sys.stderr
import agent  # noqa: E402  (compiles + warms up, same as the competition harness)
sys.stdout = _out
init_s = time.perf_counter() - t0
E = agent.ENGINE
zs = sys.modules["zsearch"]

fens = [l.strip() for l in open(a.fens) if l.strip() and not l.startswith("#")]
rows, total, ttot = [], 0, 0.0
for i, fen in enumerate(fens):
    E.new_game()
    t = time.perf_counter()
    mv, sc, d = E.search(fen, 1e9, 1e9, max_depth=a.depth)
    dt = time.perf_counter() - t
    n = int(E.sinfo[zs.SI_NODES])
    total += n; ttot += dt
    rows.append((i + 1, mv, sc, d, n, dt))
    if not a.quiet:
        print(f"{i+1:3d} {mv:6s} d{d:<3d} s{sc:<7d} nodes {n:9d}  {dt*1000:8.1f} ms", file=sys.stderr)

sig = hashlib.sha256(",".join(f"{r[1]}:{r[4]}" for r in rows).encode()).hexdigest()[:16]
res = dict(build=agent.BUILD, depth=a.depth, positions=len(fens), nodes=total,
           move_node_sha=sig, search_s=round(ttot, 3), nps=int(total / ttot), init_s=round(init_s, 2))
if a.json:
    print(json.dumps(res))
else:
    print("===========================")
    print(f"Build           : {res['build']}")
    print(f"Init (s)        : {res['init_s']}")
    print(f"Total time (ms) : {int(ttot*1000)}")
    print(f"Nodes searched  : {total}")
    print(f"Nodes/second    : {res['nps']}")
    print(f"Move/node sha   : {sig}")

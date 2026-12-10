#!/usr/bin/env python3
"""Engine vs Stockfish at several UCI_Elo levels; fit overall Elo.
Example: python3 testing/gauntlet.py sage --levels 1600 1800 2000 --games 60 --tc 10+0.1 -c 4
Per level estimate = SF_Elo + 400log10(s/(1-s)); overall = inverse-variance weighted mean
(levels with score <10% or >90% are excluded as unreliable)."""
import argparse, math, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import match
ap = argparse.ArgumentParser()
ap.add_argument("engine"); ap.add_argument("--levels", type=int, nargs="+", default=[1600, 1800, 2000])
ap.add_argument("--games", type=int, default=60); ap.add_argument("--tc", default="10+0.1")
ap.add_argument("-c", "--concurrency", type=int, default=4)
a = ap.parse_args()
est = []
for lv in a.levels:
    r = match.run(a.engine, f"sf:{lv}", a.tc, a.games, a.concurrency, tag=f"gauntlet_{a.engine}_{lv}_{a.tc.replace('+','p')}_{int(time.time())}")
    match.report(a.engine, f"sf:{lv}", r)
    if r["n"] and 0.1 <= r["score"] <= 0.9: est.append((lv + r["elo"], r["err"]))
if est:
    wsum = sum(1 / e ** 2 for _, e in est)
    m = sum(x / e ** 2 for x, e in est) / wsum
    print(f"OVERALL {a.engine}: ~{m:.0f} +/- {1.0 / math.sqrt(wsum):.0f} (95%, vs SF UCI_Elo scale) from levels {[round(x) for x,_ in est]}")
else: print("no usable levels (all scores outside 10-90%); change --levels")

"""Perft regression for zboard (movegen/make/unmake) vs python-chess-verified reference counts."""
import os, sys, time
sys.path.insert(0, os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else "<repo>"))
import numpy as np, zboard as zb
CASES = [  # (fen, depth, nodes)  standard chessprogramming.org perft suite
 ("rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1", 5, 4865609),
 ("r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1", 4, 4085603),
 ("8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 w - - 0 1", 5, 674624),
 ("r3k2r/Pppp1ppp/1b3nbN/nP6/BBP1P3/q4N2/Pp1P2PP/R2Q1RK1 w kq - 0 1", 4, 422333),
 ("rnbq1k1r/pp1Pbppp/2p5/8/2B5/8/PPP1NnPP/RNBQK2R w KQ - 1 8", 4, 2103487),
 ("r4rk1/1pp1qppp/p1np1n2/2b1p1B1/2B1P1b1/P1NP1N2/1PP1QPPP/R4RK1 w - - 0 10", 4, 3894594),
]
fail = 0
for fen, d, exp in CASES:
    bd, st, undo, hs = zb.new_state(); zb.set_fen(bd, st, fen); st[zb.ST_PLY] = 0
    mv = np.zeros((zb.MAX_PLY + 2, 256), dtype=np.int32)
    t = time.perf_counter(); n = zb.perft(bd, st, undo, hs, d, mv); dt = time.perf_counter() - t
    ok = n == exp; fail += not ok
    print(f"{'OK ' if ok else 'BAD'} d{d} {n:>9d} (exp {exp}) {dt:6.2f}s  {fen}")
sys.exit(1 if fail else 0)

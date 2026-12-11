"""Fixed-depth search speed of sage_epyc with a given net (width affects eval cost only).
python nps_bench.py NET.npz [--depth 9] [--engine_dir ../sage_epyc]"""
import argparse, os, sys, time
ap = argparse.ArgumentParser(); ap.add_argument('net'); ap.add_argument('--depth', type=int, default=9)
ap.add_argument('--engine_dir', default=os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'sage_epyc'))
a = ap.parse_args(); sys.path.insert(0, os.path.abspath(a.engine_dir))
import zengine
FENS = ["rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1",
 "r1bqkb1r/pppp1ppp/2n2n2/4p3/2B1P3/5N2/PPPP1PPP/RNBQK2R w KQkq - 4 4",
 "r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1",
 "8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 w - - 0 1",
 "r4rk1/1pp1qppp/p1np1n2/2b1p1B1/2B1P1b1/P1NP1N2/1PP1QPPP/R4RK1 w - - 0 10",
 "2r3k1/pp3ppp/4p3/3pP3/3P4/P4N2/1P3PPP/2R3K1 w - - 0 25",
 "8/5pk1/6p1/3P4/5P2/6PK/8/8 w - - 0 50",
 "r1b2rk1/2q1bppp/p2p1n2/np2p3/3PP3/5N1P/PPBN1PP1/R1BQR1K1 w - - 0 13",
 "4r1k1/1p3pp1/p1p4p/8/2P5/1P3B1P/P4PP1/3R2K1 b - - 0 28",
 "8/8/4k3/3p4/3K1P2/8/8/8 w - - 0 60"]
e = zengine.Engine(a.net); e.search(FENS[0], 200, 400, max_depth=5)   # warm-up / compile
nodes = 0; t = time.perf_counter()
for f in FENS:
    e.new_game(); e.search(f, 1e9, 1e9, max_depth=a.depth); nodes += e.last_info['stats']['nodes']
dt = time.perf_counter() - t
print('%s depth %d: %d nodes %.2fs  %.0f nodes/s' % (os.path.basename(a.net), a.depth, nodes, dt, nodes / dt))

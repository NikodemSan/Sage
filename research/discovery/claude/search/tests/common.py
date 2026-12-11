import sys, os, time
def load(d=None):
    d = None if d in (None,'-') else d
    d = d or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    sys.path.insert(0, d)
    t=time.perf_counter()
    import zengine, zsearch, zboard, zeval
    E = zengine.Engine(os.path.join(d,'weights.npz'))
    print(f'# loaded {d} in {time.perf_counter()-t:.1f}s', flush=True)
    return E, zengine, zsearch, zboard, zeval
BENCH = [
 'rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1',
 'r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1',
 '8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 w - - 0 1',
 'r4rk1/1pp1qppp/p1np1n2/2b1p1B1/2B1P1b1/P1NP1N2/1PP1QPPP/R4RK1 w - - 0 10',
 'rnbq1k1r/pp1Pbppp/2p5/8/2B5/8/PPP1NnPP/RNBQK2R w KQ - 1 8',
 '2r3k1/pp3ppp/4p3/3pP3/1P1P4/P2R2P1/5P1P/6K1 w - - 0 30',
 'r1bqkb1r/pppp1ppp/2n2n2/4p3/2B1P3/5N2/PPPP1PPP/RNBQK2R w KQkq - 4 4',
 '6k1/5ppp/8/8/8/8/5PPP/3R2K1 w - - 0 1',
]
def fixed_depth(E, fen, d):
    E.new_game(); E.abort=False
    t=time.perf_counter()
    mv,sc,dep = E.search(fen, 1e9, 1e9, max_depth=d)
    return mv, sc, int(E.sinfo[0]), time.perf_counter()-t

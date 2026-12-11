"""Perft: zboard vs python-chess (python-chess counts computed live, depth-limited for speed)."""
import sys, os, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ['NUMBA_NUM_THREADS'] = '1'
import numpy as np, chess
import zboard as zb

KNOWN = {  # chessprogramming wiki reference values
 "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1": [20, 400, 8902, 197281, 4865609],
 "r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1": [48, 2039, 97862, 4085603],
 "8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 w - - 0 1": [14, 191, 2812, 43238, 674624],
 "r3k2r/Pppp1ppp/1b3nbN/nP6/BBP1P3/q4N2/Pp1P2PP/R2Q1RK1 w kq - 0 1": [6, 264, 9467, 422333, 15833292],
 "r2q1rk1/pP1p2pp/Q4n2/bbp1p3/Np6/1B3NBn/pPPP1PPP/R3K2R b KQ - 0 1": [6, 264, 9467, 422333],
 "rnbq1k1r/pp1Pbppp/2p5/8/2B5/8/PPP1NnPP/RNBQK2R w KQ - 1 8": [44, 1486, 62379, 2103487],
 "r4rk1/1pp1qppp/p1np1n2/2b1p1B1/2B1P1b1/P1NP1N2/1PP1QPPP/R4RK1 w - - 0 10": [46, 2079, 89890, 3894594],
}
EDGE = [  # computed by python-chess
 "8/8/8/K2pP2r/8/8/8/7k w - d6 0 1",      # EP discovered check along rank (illegal)
 "8/8/8/KPp4r/8/8/8/7k w - c6 0 1",
 "8/8/3k4/8/2pP4/8/8/3RK3 b - d3 0 1",    # EP pawn pinned? (d-file rook)
 "8/8/8/8/k2Pp2Q/8/8/3K4 b - d3 0 1",     # horizontal pin on EP
 "8/8/4k3/8/2pP4/8/B7/4K3 b - d3 0 1",    # diagonal: EP gets out of / into check
 "8/5k2/8/2Pp4/8/8/8/4K3 w - d6 0 1",
 "4k3/8/8/2Pp4/8/8/8/4K2b w - d6 0 1",   # bishop check: EP? no
 "8/8/1k6/2b5/2pP4/8/5K2/8 b - d3 0 1",
 "r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1",
 "r3k2r/8/8/8/8/8/8/R3K2R b KQkq - 0 1",
 "r3k2r/8/8/8/8/8/5r2/R3K2R w KQkq - 0 1",  # f2 rook: castling through/into check
 "r3k2r/8/8/8/8/8/1r6/R3K2R w KQkq - 0 1",  # b1 attacked only - queenside still OK
 "r3k2r/8/8/8/8/8/8/R3K2R w - - 0 1",
 "4k3/8/8/8/8/8/8/R3K2R w KQ - 0 1",
 "1r2k2r/8/8/8/8/8/8/R3K2R w KQk - 0 1",
 "n1n5/PPPk4/8/8/8/8/4Kppp/5N1N b - - 0 1",  # promotions
 "n1n5/PPPk4/8/8/8/8/4Kppp/5N1N w - - 0 1",
 "8/P1k5/K7/8/8/8/8/8 w - - 0 1",
 "K1k5/8/P7/8/8/8/8/8 w - - 0 1",
 "8/8/2k5/5q2/5n2/8/5K2/8 b - - 0 1",
 "r1bqkbnr/pppppppp/n7/8/8/P7/1PPPPPPP/RNBQKBNR w KQkq - 2 2",
 "3k4/3p4/8/K1P4r/8/8/8/8 b - - 0 1",
 "8/8/4k3/8/2p5/8/B2P4/5K2 w - - 0 1",
 "8/8/1k6/2b5/2pP4/8/5K2/8 b - d3 0 1",
 "5k2/8/8/8/8/8/8/4K2R w K - 0 1",
 "3k4/8/8/8/8/8/8/R3K3 w Q - 0 1",
 "r3k2r/1b4bq/8/8/8/8/7B/R3K2R w KQkq - 0 1",
 "r3k2r/8/3Q4/8/8/5q2/8/R3K2R b KQkq - 0 1",
 "2K2r2/4P3/8/8/8/8/8/3k4 w - - 0 1",
 "8/8/1P2K3/8/2n5/1q6/8/5k2 b - - 0 1",
 "4k3/1P6/8/8/8/8/K7/8 w - - 0 1",
 "8/P1k5/K7/8/8/8/8/8 w - - 0 1",
 "K1k5/8/P7/8/8/8/8/8 w - - 0 1",
 "8/k1P5/8/1K6/8/8/8/8 w - - 0 1",
 "8/8/2k5/5q2/5n2/8/5K2/8 b - - 0 1",
]

def pc_perft(b, d):
    if d == 0: return 1
    if d == 1: return b.legal_moves.count()
    t = 0
    for m in b.legal_moves:
        b.push(m); t += pc_perft(b, d - 1); b.pop()
    return t

def zb_divide(fen, d):
    bd, st, undo, hs = zb.new_state(); zb.set_fen(bd, st, fen)
    st[zb.ST_HISTLEN] = 0; hs[0] = zb.compute_hash(bd, st)
    mvbuf = np.zeros((zb.MAX_PLY + 2, 256), dtype=np.int32)
    n = zb.gen_moves(bd, st, mvbuf[0], False); out = {}
    for i in range(n):
        m = int(mvbuf[0, i])
        if zb.make_move(bd, st, undo, hs, m):
            out[zb.move_to_uci(m)] = zb.perft(bd, st, undo, hs, d - 1, mvbuf); zb.unmake_move(bd, st, undo, m)
    return out

def zb_perft(fen, d):
    bd, st, undo, hs = zb.new_state(); zb.set_fen(bd, st, fen)
    st[zb.ST_HISTLEN] = 0; hs[0] = zb.compute_hash(bd, st)
    mvbuf = np.zeros((zb.MAX_PLY + 2, 256), dtype=np.int32)
    return zb.perft(bd, st, undo, hs, d, mvbuf)

fails = 0
maxd = int(sys.argv[1]) if len(sys.argv) > 1 else 4
print("== reference suite ==")
for fen, ref in KNOWN.items():
    for d in range(1, min(len(ref), maxd) + 1):
        got = zb_perft(fen, d)
        ok = got == ref[d - 1]; fails += not ok
        print(f"{'OK ' if ok else 'BAD'} d{d} {got:>10} ref {ref[d-1]:>10}  {fen}")
print("== edge cases vs python-chess (depth 4, divide on mismatch) ==")
for fen in EDGE:
    for d in (1, 2, 3, 4):
        b = chess.Board(fen)
        ref = pc_perft(b, d); got = zb_perft(fen, d)
        if got != ref:
            fails += 1
            print(f"BAD d{d} {got} ref {ref} {fen}")
            zd = zb_divide(fen, d)
            pd = {}
            for m in b.legal_moves:
                b.push(m); pd[m.uci()] = pc_perft(b, d - 1); b.pop()
            for k in sorted(set(zd) | set(pd)):
                if zd.get(k) != pd.get(k): print("   ", k, zd.get(k), pd.get(k))
            break
    else:
        print(f"OK  d1-4 {got:>8} {fen}")
print("FAILS:", fails)

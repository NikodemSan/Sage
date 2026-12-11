"""Random make/unmake/null walks: incremental hash vs compute_hash, full state restoration,
and engine hash vs hash of python-chess FEN of the same position (EP convention)."""
import sys, os, random
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import numpy as np, chess
import zboard as zb

rng = random.Random(int(sys.argv[1]) if len(sys.argv) > 1 else 1)
STARTS = ["rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1",
          "r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1",
          "8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 w - - 0 1",
          "r3k2r/Pppp1ppp/1b3nbN/nP6/BBP1P3/q4N2/Pp1P2PP/R2Q1RK1 w kq - 0 1",
          "8/8/8/K2p3r/4P3/8/8/7k w - - 0 1",
          "4k3/8/8/8/1p1p1p1p/8/PPPPPPPP/4K3 w - - 0 1"]
def fen_hash(fen):
    bd, st, _, _ = zb.new_state(); zb.set_fen(bd, st, fen); return int(zb.compute_hash(bd, st))

stats = dict(nodes=0, inc_vs_scratch=0, restore=0, null_bad=0, fen_legal_mismatch=0, fen_xfen_mismatch=0, uci_mismatch=0)
examples = []
for game in range(int(sys.argv[2]) if len(sys.argv) > 2 else 300):
    fen = rng.choice(STARTS)
    b = chess.Board(fen)
    bd, st, undo, hs = zb.new_state(); zb.set_fen(bd, st, fen)
    st[zb.ST_HISTLEN] = 0; hs[0] = zb.compute_hash(bd, st)
    mv = np.zeros(256, dtype=np.int32)
    stack = []
    for step in range(rng.randint(10, 120)):
        n = zb.gen_moves(bd, st, mv, False)
        legal = []
        for i in range(n):
            m = int(mv[i])
            if zb.make_move(bd, st, undo, hs, m):
                zb.unmake_move(bd, st, undo, m); legal.append(m)
        if sorted(zb.move_to_uci(m) for m in legal) != sorted(m.uci() for m in b.legal_moves):
            stats['uci_mismatch'] += 1; break
        if not legal or st[zb.ST_PLY] >= zb.MAX_PLY - 2: break
        # null move probe
        if not zb.in_check(bd, st) and rng.random() < 0.3:
            bd0, st0 = bd.copy(), st.copy()
            zb.make_null(bd, st, undo, hs)
            hn = int(hs[st[zb.ST_HISTLEN] + st[zb.ST_PLY]])
            if hn != int(zb.compute_hash(bd, st)): stats['null_bad'] += 1
            zb.unmake_null(st, undo)
            if not (np.array_equal(bd, bd0) and np.array_equal(st, st0)): stats['null_bad'] += 1
        m = rng.choice(legal)
        bd0, st0, h0 = bd.copy(), st.copy(), int(hs[st[zb.ST_PLY]])
        zb.make_move(bd, st, undo, hs, m)
        b.push_uci(zb.move_to_uci(m))
        stats['nodes'] += 1
        hi = int(hs[st[zb.ST_HISTLEN] + st[zb.ST_PLY]])
        if hi != int(zb.compute_hash(bd, st)): stats['inc_vs_scratch'] += 1
        hl = fen_hash(b.fen())
        if hi != hl:
            stats['fen_legal_mismatch'] += 1
            if len(examples) < 5: examples.append((b.fen(), b.fen(en_passant='fen'), zb.move_to_uci(m)))
        if hi != fen_hash(b.fen(en_passant='fen')): stats['fen_xfen_mismatch'] += 1
        stack.append((m, bd0, st0))
    while stack:
        m, bd0, st0 = stack.pop()
        zb.unmake_move(bd, st, undo, m)
        if not (np.array_equal(bd, bd0) and np.array_equal(st, st0)): stats['restore'] += 1
print(stats)
for e in examples: print("legal-EP FEN", e[0], "| xfen", e[1], "| last move", e[2])

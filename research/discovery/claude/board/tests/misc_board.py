"""Misc board checks: move-encoding width, pseudo-legal count vs mvbuf(256), invalid-EP FEN corruption,
bogus castling rights in FEN, set_fen field handling."""
import sys, os, random
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import numpy as np, chess
import zboard as zb

def load(fen):
    bd, st, undo, hs = zb.new_state(); zb.set_fen(bd, st, fen); st[zb.ST_HISTLEN] = 0; hs[0] = zb.compute_hash(bd, st)
    return bd, st, undo, hs

# 1. encoding width over random games + all special moves
rng = random.Random(3); mx = 0; flags_seen = 0
for g in range(200):
    b = chess.Board(rng.choice([chess.STARTING_FEN, "n1n5/PPPk4/8/8/8/8/4Kppp/5N1N b - - 0 1",
                                "r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1"]))
    for _ in range(80):
        if b.is_game_over(): break
        bd, st, undo, hs = load(b.fen()); mv = np.zeros(256, np.int32); n = zb.gen_moves(bd, st, mv, False)
        for m in mv[:n]:
            mx = max(mx, int(m)); flags_seen |= int(m) & (0xF << 17)
        b.push(rng.choice(list(b.legal_moves)))
print(f"1. max encoded move = {mx:#x} (< 0x200000: {mx < 0x200000}); flags seen = {flags_seen:#x}")

# 2. pseudo-legal counts (mvbuf rows are 256)
for fen in ["R6R/3Q4/1Q4Q1/4Q3/2Q4Q/Q4Q2/pp1Q4/kBNN1KB1 w - - 0 1",            # 218 legal
            "3Q4/1Q4Q1/4Q3/2Q4R/Q4Q2/3Q4/1Q4Rp/1K1BBNNk w - - 0 1",              # 218 legal
            "R6R/3Q4/1Q4Q1/4Q3/2Q4Q/Q4Q2/pp1Q4/kBNNrKB1 w - - 0 1"]:           # same + checking rook
    bd, st, undo, hs = load(fen); mv = np.zeros(400, np.int32); n = zb.gen_moves(bd, st, mv, False)
    try: legal = chess.Board(fen).legal_moves.count()
    except Exception as e: legal = repr(e)
    print(f"2. pseudo={n} legal(pc)={legal} {fen}")

# 3. FEN with an EP square that python-chess would never emit (no pawn behind it)
fen = "4k3/8/8/3P4/8/8/8/4K3 w - e6 0 1"
bd, st, undo, hs = load(fen); mv = np.zeros(256, np.int32); n = zb.gen_moves(bd, st, mv, False)
ep = [int(m) for m in mv[:n] if int(m) & zb.F_EP]
print("3. EP moves generated from bogus e6:", [zb.move_to_uci(m) for m in ep])
if ep:
    bd0 = bd.copy(); zb.make_move(bd, st, undo, hs, ep[0])
    print("   hash after make == compute_hash?", hs[1] == zb.compute_hash(bd, st))
    zb.unmake_move(bd, st, undo, ep[0])
    print("   board restored after unmake?", np.array_equal(bd, bd0), "e5 now holds piece", int(bd[65]))

# 4. castling rights the board can't support
for fen in ["4k3/8/8/8/8/8/8/4K3 w KQkq - 0 1", "r3k2r/8/8/8/8/8/8/4K3 w KQkq - 0 1", "4k3/8/8/8/8/8/8/R3K2R w KQkq - 0 1"]:
    bd, st, undo, hs = load(fen); mv = np.zeros(256, np.int32); n = zb.gen_moves(bd, st, mv, False)
    cas = [zb.move_to_uci(int(m)) for m in mv[:n] if int(m) & zb.F_CASTLE]
    clean = chess.Board(fen).fen()
    print(f"4. {fen}: castle moves {cas}; st castle={st[zb.ST_CASTLE]}; hash==hash(python-chess clean fen '{clean}')?",
          zb.compute_hash(bd, st) == load(clean)[3][0])

# 5. set_fen: halfmove parsed, fullmove ignored, 4-field EPD, stale state
bd, st, undo, hs = load("4k3/8/8/8/8/8/8/4K3 w - - 37 99"); print("5. ST_HALF =", st[zb.ST_HALF])
bd, st, undo, hs = load("4k3/8/8/8/8/8/8/4K3 b - -"); print("   EPD 4 fields: ST_HALF =", st[zb.ST_HALF], "side", st[zb.ST_SIDE])

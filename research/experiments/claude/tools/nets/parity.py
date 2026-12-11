"""Engine parity test for a net: python3 parity.py <engine_dir> [n_walks]
 (a) incremental evaluate (nn_push + deltas/ensure, random walks with backtracking) == fresh nn_refresh evaluate
 (b) fresh engine evaluate (>6 pieces, halfmove 0) == training-side np_eval with engine material scaling
"""
import sys, os, random
import numpy as np
ED = os.path.abspath(sys.argv[1]); NW = int(sys.argv[2]) if len(sys.argv) > 2 else 300
os.environ['SAGE_STAGE3E_MOPUP'] = '0'
sys.path.insert(0, ED); os.chdir(ED)
import chess
import zboard as zb, zeval as ze
sys.path.insert(1, '<home>/Sage/training')
from nnue_common import np_eval, PAD
z = np.load(os.path.join(ED, 'weights.npz'), allow_pickle=True)
w1 = np.ascontiguousarray(z['w1'].astype(np.int16)); b1 = np.ascontiguousarray(z['b1'].astype(np.int16))
w2 = np.ascontiguousarray(z['w2'].astype(np.int16).astype(np.float64)); b2 = np.int32(int(z['b2']))
H = w1.shape[1]; print('net', w1.shape, 'KING_REGION', list(ze.KING_REGION[:8]), list(ze.KING_REGION[::8]))
W = {k: z[k] for k in ('w1', 'w2', 'mg', 'eg')}
PV = {1: 100, 2: 320, 3: 330, 4: 500, 5: 900, 6: 0}

def fresh_eval(fen):
    bd, st, undo, hs = zb.new_state(); acc = np.zeros((zb.MAX_PLY + 2, 2, H + 16), np.int32)
    zb.set_fen(bd, st, fen); st[zb.ST_PLY] = 0
    ze.nn_refresh(bd, acc, 0, w1, b1)
    return int(ze.evaluate(bd, st, 1, ze.TBL_MG, ze.TBL_EG, acc, 0, w1, w2, b2))

def np_ref(b):
    pcs = sorted(((0 if p.color else 1) * 6 + p.piece_type - 1) * 64 + sq for sq, p in b.piece_map().items())
    arr = np.full((1, 32), PAD, np.uint16); arr[0, :len(pcs)] = pcs
    raw = int(np_eval(W, arr, np.array([0 if b.turn else 1]), np.array([[b.king(True), b.king(False)]]))[0])
    mat = sum(PV[p.piece_type] for p in b.piece_map().values())
    return (raw * (208 + mat // 120)) // 256

rng = random.Random(1)
na = nb_ = bad_a = bad_b = 0; kingcross = 0
mv = np.zeros(256, np.int32)
for walk in range(NW):
    bd, st, undo, hs = zb.new_state(); acc = np.zeros((zb.MAX_PLY + 2, 2, H + 16), np.int32)
    cb = chess.Board()
    for _ in range(rng.randint(0, 40)):           # random opening
        ms = list(cb.legal_moves)
        if not ms: break
        cb.push(rng.choice(ms))
    if cb.is_game_over(): continue
    zb.set_fen(bd, st, cb.fen()); st[zb.ST_PLY] = 0
    ze.nn_refresh(bd, acc, 0, w1, b1)
    stack = []; ply = 0
    for step in range(30):
        if stack and rng.random() < 0.3:          # backtrack
            m = stack.pop(); zb.unmake_move(bd, st, undo, m); cb.pop(); ply -= 1
            continue
        n = zb.gen_moves(bd, st, mv, False); cand = [int(x) for x in mv[:n]]; rng.shuffle(cand)
        done = False
        for m in cand:
            ze.nn_push(bd, st, m, acc, ply, w1)
            if zb.make_move(bd, st, undo, hs, m):
                done = True; break
        if not done or ply >= 60: break
        u = zb.move_to_uci(m); mm = chess.Move.from_uci(u)
        if cb.piece_type_at(mm.from_square) == chess.KING: kingcross += 1
        cb.push(mm); stack.append(m); ply += 1
        inc = int(ze.evaluate(bd, st, 1, ze.TBL_MG, ze.TBL_EG, acc, ply, w1, w2, b2))
        fr = fresh_eval(cb.fen()); na += 1
        if inc != fr: bad_a += 1
        if len(cb.piece_map()) > 6:
            f0 = fresh_eval(' '.join(cb.fen().split()[:4]) + ' 0 1'); nb_ += 1
            if f0 != np_ref(cb): bad_b += 1
print('(a) incremental vs refresh: %d/%d mismatches (king moves %d)' % (bad_a, na, kingcross))
print('(b) engine vs np_eval contract: %d/%d mismatches' % (bad_b, nb_))

"""Check sage_epyc's drawish-endgame scaling (zeval.eg_scale) against the offline rule in scale_check.py.
python test_eg_scale.py [--engine_dir ../sage_epyc] [--net nets/sf_v4_ft.npz] [--n 4000]
Runs the real engine evaluate() on held-out positions with SAGE_EG_SCALE=0 and =1 (separate processes,
mop-up off) and checks: scaled == unscaled * factor // 64 with the factor from the rule, and positions
the rule does not touch are unchanged."""
import argparse, json, os, subprocess, sys
import numpy as np

ap = argparse.ArgumentParser()
ap.add_argument('--engine_dir', default=os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'sage_epyc'))
ap.add_argument('--net', default='nets/sf_v4_ft.npz'); ap.add_argument('--n', type=int, default=4000)
ap.add_argument('--ocb', type=int, default=48)
ap.add_argument('--_worker', default='')
a = ap.parse_args()

if a._worker:   # child: evaluate FENs with the engine, print JSON list
    sys.path.insert(0, os.path.abspath(a.engine_dir))
    import zboard as zb, zeval as ze
    z = np.load(a.net)
    w1 = np.ascontiguousarray(z['w1'].astype(np.int16)); b1 = np.ascontiguousarray(z['b1'].astype(np.int16))
    w2 = np.ascontiguousarray(z['w2'].astype(np.int16).astype(np.float64)); b2 = np.int32(int(z['b2']))
    bd, st, undo, hs = zb.new_state(); acc = np.zeros((zb.MAX_PLY + 2, 2, w1.shape[1] + 16), np.int32)
    out = []
    for fen in json.load(open(a._worker)):
        zb.set_fen(bd, st, fen); st[zb.ST_PLY] = 0; ze.nn_refresh(bd, acc, 0, w1, b1)
        out.append(int(ze.evaluate(bd, st, 1, ze.TBL_MG, ze.TBL_EG, acc, 0, w1, w2, b2)))
    print(json.dumps(out)); sys.exit()

import chess
from nnue_common import list_shards, split_files, load_shards, PAD
_, vsf, vli = split_files(list_shards())
V = load_shards(vli[:3])
P, S = V['pieces'], V['stm']
rng = np.random.default_rng(0)
def board(i):
    b = chess.Board(None)
    for p in P[i]:
        if p == PAD: continue
        c, t = divmod(int(p) // 64, 6); b.set_piece_at(int(p) % 64, chess.Piece(t + 1, c == 0))
    b.turn = (S[i] == 0); return b
npc = (P != PAD).sum(1)
cand = np.concatenate([np.where(npc <= 10)[0], rng.choice(len(P), a.n, replace=False)])
fens, boards = [], []
for i in rng.permutation(cand)[:a.n]:
    b = board(i)
    if b.is_valid(): boards.append(b); fens.append(b.fen().split()[0] + (' w' if b.turn else ' b') + ' - - 0 1')
tmp = os.path.abspath('ckpt/eg_scale_fens.json'); os.makedirs('ckpt', exist_ok=True); json.dump(fens, open(tmp, 'w'))
def run(flag):
    env = dict(os.environ, SAGE_NUMBA_CACHE='0', SAGE_EG_SCALE=flag, SAGE_EG_SCALE_OCB=str(a.ocb), SAGE_STAGE3E_MOPUP='0')
    r = subprocess.run([sys.executable, __file__, '--engine_dir', a.engine_dir, '--net', a.net, '--_worker', tmp],
                       env=env, capture_output=True, text=True, check=True)
    return np.array(json.loads(r.stdout.strip().splitlines()[-1]))
off, on = run('0'), run('1')
V_ = {chess.PAWN: 100, chess.KNIGHT: 320, chess.BISHOP: 330, chess.ROOK: 500, chess.QUEEN: 900}
exp = []; touched = 0
for b, e in zip(boards, off):
    npm = [sum(V_[pt] * len(b.pieces(pt, c)) for pt in (2, 3, 4, 5)) for c in (True, False)]
    pawns = [len(b.pieces(chess.PAWN, c)) for c in (True, False)]
    bs = [list(b.pieces(chess.BISHOP, c)) for c in (True, False)]
    sf = 64
    if e != 0:
        favw = (e > 0) == b.turn; f, o = (0, 1) if favw else (1, 0)
        if len(bs[0]) == 1 and len(bs[1]) == 1 and npm == [330, 330] and \
           (chess.square_file(bs[0][0]) + chess.square_rank(bs[0][0])) % 2 != (chess.square_file(bs[1][0]) + chess.square_rank(bs[1][0])) % 2:
            sf = a.ocb
        if pawns[f] == 0 and npm[f] > 0 and npm[f] - npm[o] <= 330 and len(b.piece_map()) <= 10:
            sf = min(sf, 0 if npm[f] < 500 else (4 if npm[o] <= 330 else 14))
    touched += sf < 64; exp.append(e * sf // 64)
exp = np.array(exp)
print('positions %d, touched by the rule %d, engine scaled == expected: %d mismatches; untouched changed: %d' % (
    len(off), touched, int((on != exp).sum()), int(((exp == off) & (on != off)).sum())))

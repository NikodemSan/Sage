"""Offline check of drawish-endgame eval scaling on held-out positions (no engine, no games).
python scale_check.py nets/sf_v4_ft.npz [--max_shards 0] [--ocb 32] [--nopawn_minor 0 --nopawn_le_bishop 4 --nopawn_other 14]

Engine-equivalent eval = NNUE (np_eval) x material scale (208 + material/120)/256, as in sage_epyc
zeval.evaluate (the fifty-move fade and mop-up term are left out: data has no move counter).
Rules (factors out of 64, applied to the side the eval favours, Stockfish-style):
  OCB: each side exactly one bishop and no other non-pawn piece, bishops on opposite colours -> x ocb/64
  no-pawn: the favoured side has no pawns and is at most a bishop (330) ahead in non-pawn material
           -> x 0 if it has less than a rook (it cannot win), x nopawn_le_bishop if the other side has
              at most a bishop, else x nopawn_other
Reports, per category, error vs Stockfish's score (sigmoid space, K=400) and the mean signed error in cp
(over-optimism of the favoured side), before and after scaling.
"""
import argparse
import numpy as np
from nnue_common import list_shards, split_files, load_shards, np_eval, PAD

ap = argparse.ArgumentParser()
ap.add_argument('net'); ap.add_argument('--max_shards', type=int, default=0)
ap.add_argument('--ocb', type=int, default=32)
ap.add_argument('--nopawn_minor', type=int, default=0)
ap.add_argument('--nopawn_le_bishop', type=int, default=4)
ap.add_argument('--nopawn_other', type=int, default=14)
a = ap.parse_args()

files = list_shards()
if a.max_shards: files = files[:a.max_shards]
_, vsf, vli = split_files(files)
V = load_shards(vsf + vli)
P = V['pieces']; N = len(P)
VAL = np.array([100, 320, 330, 500, 900, 0, 0])   # P N B R Q K pad

# piece census per side (vectorised, chunked)
def census(P):
    out = {k: np.zeros((len(P), 2), np.int32) for k in ('p', 'n', 'b', 'r', 'q', 'npm', 'blight')}
    for i in range(0, len(P), 1_000_000):
        p = P[i:i + 1_000_000].astype(np.int32); valid = p != PAD
        t = np.where(valid, (p // 64) % 6, 6); side = np.where(p < 384, 0, 1); sq = p % 64
        light = ((sq % 8 + sq // 8) % 2) == 1
        for s in (0, 1):
            m = valid & (side == s)
            for k, ty in (('p', 0), ('n', 1), ('b', 2), ('r', 3), ('q', 4)):
                out[k][i:i + len(p), s] = (m & (t == ty)).sum(1)
            out['blight'][i:i + len(p), s] = (m & (t == 2) & light).sum(1)
            out['npm'][i:i + len(p), s] = np.where(m & (t >= 1) & (t <= 4), VAL[np.clip(t, 0, 6)], 0).sum(1)
    return out

C = census(P)
mat = (C['npm'] + 100 * C['p']).sum(1)
nn = np_eval(dict(np.load(a.net)), P, V['stm'], V['kings']).astype(np.int64)   # side-to-move POV, includes baseline
ev = (nn * (208 + mat // 120)) // 256
stm = V['stm'].astype(np.int64)            # 0 = white to move
sf = V['score'].astype(np.float64)
# white-POV views for "favoured side"
evw = np.where(stm == 0, ev, -ev)
fav = np.where(evw >= 0, 0, 1)             # 0 white favoured, 1 black
oth = 1 - fav
idx = np.arange(N)
g = lambda k, s: C[k][idx, s]

ocb = (C['b'][:, 0] == 1) & (C['b'][:, 1] == 1) & (C['n'].sum(1) == 0) & (C['r'].sum(1) == 0) & (C['q'].sum(1) == 0) \
      & (C['blight'][:, 0] != C['blight'][:, 1])
nopawn = (g('p', fav) == 0) & (g('npm', fav) - g('npm', oth) <= 330) & (g('npm', fav) > 0)
f = np.full(N, 64)
f = np.where(ocb, a.ocb, f)
np_f = np.where(g('npm', fav) < 500, a.nopawn_minor, np.where(g('npm', oth) <= 330, a.nopawn_le_bishop, a.nopawn_other))
f = np.where(nopawn, np.minimum(f, np_f), f)
ev2 = ev * f // 64

sig = lambda x: 1 / (1 + np.exp(-x / 400))
def row(name, m):
    if m.sum() == 0: print('%-34s n=0' % name); return
    e1, e2, s = ev[m], ev2[m], sf[m]
    sgn = np.sign(e1)                                   # favoured-side POV for signed error
    print('%-34s n=%7d  mse_sig %.5f -> %.5f   mean optimism %+6.1f -> %+6.1f cp   |err| %5.1f -> %5.1f cp' % (
        name, m.sum(), ((sig(e1) - sig(s)) ** 2).mean(), ((sig(e2) - sig(s)) ** 2).mean(),
        (sgn * (e1 - s)).mean(), (sgn * (e2 - s)).mean(), np.abs(e1 - s).mean(), np.abs(e2 - s).mean()))

print('net', a.net, 'held-out positions', N)
row('all held-out positions', np.ones(N, bool))
row('pure opposite-coloured bishops', ocb)
row('favoured side no pawns, <= bishop up', nopawn)
row('  ... of which favoured has < rook', nopawn & (g('npm', fav) < 500))
row('any position scaled', f < 64)
for src, nm in ((0, 'self-play'), (1, 'lichess')):
    row('scaled, %s only' % nm, (f < 64) & (V['src'] == src))

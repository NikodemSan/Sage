"""Verify an exported net and compare against the old weights.npz.
python evalnet.py nets/sf_v1.npz [--ckpt ckpt/last.pt] [--shards 2] [--lam 0.8]
 1. float model vs numpy integer eval (zeval core math) on N positions
 2. numpy integer eval (with engine material scaling) vs the REAL zeval.evaluate (numba) on N positions
 3. old vs new: correlation with Stockfish labels + val loss on held-out shards (same shards train.py holds out)
"""
import argparse, os, sys
import numpy as np, torch, chess
from nnue_common import *

ap = argparse.ArgumentParser()
ap.add_argument('net'); ap.add_argument('--ckpt', default='ckpt/last.pt')
ap.add_argument('--max_shards', type=int, default=0)
ap.add_argument('--lam', type=float, default=0.8); ap.add_argument('--nverify', type=int, default=400)
ap.add_argument('--old', default=os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'weights.npz'))
a = ap.parse_args()

files = list_shards()
if a.max_shards: files = files[:a.max_shards]
_, vsf, vli = split_files(files)
V = load_shards(vsf + vli)
n = len(V['score']); print('val positions', n)
new = dict(np.load(a.net)); old = dict(np.load(a.old, allow_pickle=True))

# ---- 1. float model vs integer eval
kbv = (new['w1'].shape[0] - 1) // 768; hv = new['w1'].shape[1]
model = SageNet(kbv, hv); model.load_state_dict(torch.load(a.ckpt, map_location='cpu')); model.eval()
k = a.nverify
P = V['pieces'][:k]; S = V['stm'][:k]; K_ = V['kings'][:k]
base, bkt = baseline_and_bucket(P, S)
f, s, _ = np_features(P, S, K_, kbv)
with torch.no_grad():
    fl = model(torch.tensor(f), torch.tensor(s), torch.tensor(base), torch.tensor(bkt).long()).numpy()
iq = np_eval(new, P, S, K_)
d = np.abs(fl - iq)
print('[1] float vs integer(numpy): mean|d|=%.3f cp  p99=%.3f  max=%.3f  (n=%d)' % (d.mean(), np.percentile(d, 99), d.max(), k))

# ---- 2. numpy vs real zeval
os.environ['SAGE_STAGE3E_MOPUP'] = '0'
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
import zboard as zb, zeval as ze
w1 = np.ascontiguousarray(new['w1'].astype(np.int16)); HV = w1.shape[1]; b1 = new['b1']; w2 = new['w2']; b2 = np.int32(int(new['b2']))
bd, st, undo, hs = zb.new_state(); acc = np.zeros((zb.MAX_PLY + 2, 2, HV + 16), np.int32)
PV = np.array([0, 100, 320, 330, 500, 900, 20000, 100, 320, 330, 500, 900, 20000])
real = []; mine = []
sel2 = [i for i in range(k) if (P[i] != PAD).sum() > 6][:300]   # <=6 pieces: engine adds its mop-up term (not part of the net)
for i in sel2:
    b = chess.Board(None)
    for p in P[i]:
        if p == PAD: continue
        c, rest = divmod(int(p) // 64, 6)
        b.set_piece_at(int(p) % 64, chess.Piece(rest + 1, c == 0))
    b.turn = (S[i] == 0)
    zb.set_fen(bd, st, b.fen().split()[0] + (' w' if b.turn else ' b') + ' - - 0 1')
    st[zb.ST_PLY] = 0
    ze.nn_refresh(bd, acc, 0, w1, b1)
    real.append(int(ze.evaluate(bd, st, 1, ze.TBL_MG, ze.TBL_EG, acc, 0, w1, w2, b2)))
    pieces = [int(p) for p in P[i] if p != PAD]
    mat = sum(PV[(p // 64) + 1] for p in pieces if (p // 64) % 6 != 5)
    raw = int(iq[i]) if False else int(np_eval(new, P[i:i+1], S[i:i+1], K_[i:i+1])[0])
    bs = int(base[i]); res = bs + (raw - bs)   # raw includes baseline
    mine.append((res * (208 + mat // 120)) // 256)
real = np.array(real); mine = np.array(mine)
print('[2] numpy-integer (+engine material scale) vs real zeval.evaluate (>6 pieces): max|d|=%d  exact-match=%.1f%%  (n=%d)'
      % (np.abs(real - mine).max(), 100 * (real == mine).mean(), len(real)))

# ---- 3. old vs new on held-out (per source)
rng = np.random.default_rng(0)
def metrics(w, idx, name, setname):
    P_, S_, K2 = V['pieces'][idx], V['stm'][idx], V['kings'][idx]
    sc = V['score'][idx].astype(np.float64); res = V['result'][idx].astype(np.float64); src = V['src'][idx]
    if w is None: out = baseline_and_bucket(P_, S_)[0].astype(np.float64)
    else: out = np_eval(w, P_, S_, K2).astype(np.float64)
    pe = 1 / (1 + np.exp(-out / 400)); ps = 1 / (1 + np.exp(-sc / 400))
    lam = np.where(src == 1, 1.0, a.lam); tgt = lam * ps + (1 - lam) * (res + 1) / 2
    print('[3] %-9s %-18s val_loss=%.5f  corr(cp,SF cp)=%.4f  corr(sigmoid)=%.4f  MAE(sigmoid)=%.4f  (n=%d)' % (
        setname, name, ((pe - tgt) ** 2).mean(), np.corrcoef(out, sc)[0, 1], np.corrcoef(pe, ps)[0, 1], np.abs(pe - ps).mean(), len(idx)))
for setname, sel in (('selfplay', V['src'] == 0), ('lichess', V['src'] == 1)):
    ids = np.where(sel)[0]
    if len(ids) == 0: continue
    ids = np.sort(rng.choice(ids, min(len(ids), 100000), replace=False))
    for name, w in (('old weights.npz', old), ('new ' + os.path.basename(a.net), new), ('baseline only', None)):
        metrics(w, ids, name, setname)
if os.environ.get('DEBUG_PARITY'):
    bad = np.where(real != mine)[0]
    print('bad idx', bad[:10], 'real', real[bad[:10]], 'mine', mine[bad[:10]], 'npieces', [(P[i] != PAD).sum() for i in bad[:10]], 'src', V['src'][bad[:10]])

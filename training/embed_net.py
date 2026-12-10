"""Embed an exported 8-bucket weights.npz (e.g. the team's old Sage net) into a wider and/or finer-bucketed
net that computes the SAME eval, as a warm start for train.py --init_npz.
python embed_net.py ../weights.npz nets/init_k8_h512.npz --hidden 512 [--kb 16] [--noise 0.03]
 - extra hidden units: small random input weights (float std --noise), zero output weights (so eval unchanged)
 - kb 16 ('4*(rank//2)+(file//2)') refines kb 8 ('2*(rank//2)+(file//4)'): each 16-region copies its 8-region's rows
"""
import argparse, json
import numpy as np
from nnue_common import QA, OB, contract_for

ap = argparse.ArgumentParser()
ap.add_argument('src'); ap.add_argument('out')
ap.add_argument('--hidden', type=int, default=512); ap.add_argument('--kb', type=int, default=8, choices=[8, 16])
ap.add_argument('--noise', type=float, default=0.03); ap.add_argument('--seed', type=int, default=0)
a = ap.parse_args()
z = np.load(a.src, allow_pickle=True)
w1 = z['w1'].astype(np.int64); w2 = z['w2'].astype(np.int64)
nin0, h0 = w1.shape[0] - 1, w1.shape[1]
assert nin0 == 8 * 768, 'source must be an 8-bucket net'
H = a.hidden; assert H >= h0
rng = np.random.default_rng(a.seed)
src_rows = w1[:nin0].reshape(8, 768, h0)
if a.kb == 16:
    # region16 = 4*rp + fp (fp = file//2 in 0..3) -> region8 = 2*rp + fp//2
    m = [2 * (r // 4) + (r % 4) // 2 for r in range(16)]
    src_rows = src_rows[m]
kb = a.kb; nin = kb * 768
W1 = np.zeros((nin + 1, H), np.int64)
W1[:nin, :h0] = src_rows.reshape(nin, h0)
W1[nin, :h0] = w1[nin0]
if H > h0:
    W1[:nin, h0:] = np.rint(rng.standard_normal((nin, H - h0)) * a.noise * QA)
W2 = np.zeros(OB * (2 * H + 1), np.int64)
for b in range(OB):
    o0 = b * (2 * h0 + 1); o = b * (2 * H + 1)
    W2[o:o + h0] = w2[o0:o0 + h0]                    # stm half
    W2[o + H:o + H + h0] = w2[o0 + h0:o0 + 2 * h0]   # other half
    W2[o + 2 * H] = w2[o0 + 2 * h0]                  # bias
W1 = np.clip(W1, -32767, 32767).astype(np.int16); W2 = np.clip(W2, -32767, 32767).astype(np.int16)
meta = {'contract': contract_for(kb, H), 'embedded_from': a.src}
np.savez(a.out, w1=W1, b1=W1[nin].copy(), w2=W2, b2=np.int32(0), mg=z['mg'], eg=z['eg'],
         metadata=np.array(json.dumps(meta, sort_keys=True)))
print('wrote', a.out, W1.shape, W2.shape)

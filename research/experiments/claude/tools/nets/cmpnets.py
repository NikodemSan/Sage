"""Compare exported nets (integer eval) on an IDENTICAL held-out sample.
python3 cmpnets.py net1.npz net2.npz ...   (val = split_files val shards; lichess val restricted to the shards listed in VAL_LI_FIXED
if that file exists, else written there now so later comparisons use the same set)"""
import sys, os, json
sys.path.insert(0, '<home>/Sage/training')
import numpy as np
from nnue_common import *
FIX = '<scratch>/val_fixed.json'
if os.path.exists(FIX):
    vs, vl = json.load(open(FIX))
else:
    _, vs, vl = split_files(list_shards()); json.dump([vs, vl], open(FIX, 'w'))
V = load_shards(vs + vl)
rng = np.random.default_rng(0)
sets = {}
for name, s in (('selfplay', 0), ('lichess', 1)):
    ids = np.where(V['src'] == s)[0]
    sets[name] = np.sort(rng.choice(ids, min(len(ids), 200000), replace=False))
print('val shards sf/li %d/%d  sample sizes %s' % (len(vs), len(vl), {k: len(v) for k, v in sets.items()}))
for net in sys.argv[1:]:
    w = dict(np.load(net, allow_pickle=True)); r = []
    for name, idx in sets.items():
        out = np_eval(w, V['pieces'][idx], V['stm'][idx], V['kings'][idx]).astype(np.float64)
        sc = V['score'][idx].astype(np.float64); res = V['result'][idx].astype(np.float64)
        lam = 1.0 if name == 'lichess' else 0.8
        tgt = lam / (1 + np.exp(-sc / 400)) + (1 - lam) * (res + 1) / 2
        r.append(((1 / (1 + np.exp(-out / 400)) - tgt) ** 2).mean())
    print('%-40s selfplay %.5f  lichess %.5f' % (os.path.basename(net), r[0], r[1]), flush=True)

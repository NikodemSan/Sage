import os,sys,time
os.environ['SAGE_STAGE3E_MOPUP']='0'
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from common import *
import zengine, zeval as ze, zboard as zb
z=np.load(os.path.join(ROOT,'weights.npz'))
E=zengine.Engine(os.path.join(ROOT,'weights.npz'))
N=int(sys.argv[1]) if len(sys.argv)>1 else 1000
pos=random_positions(N,seed=7)
d_full=[];d_nn=[];d_alt=[]; worst=None
for b in pos:
    E.game_hashes=[]; E.set_position(b.fen())
    v=int(ze.evaluate(E.bd,E.st,E.mode,E.tbl_mg,E.tbl_eg,E.acc,0,E.w1,E.w2,E.b2))
    base,nn=ref_eval(b,z)
    # integer NN part reconstructed from engine acc (to isolate quantisation)
    h=E.w1.shape[1]; side=int(E.st[0])
    r=post(base+nn,b)
    d=abs(v-r); d_full.append(d)
    if worst is None or d>worst[0]: worst=(d,b.fen(),v,r)
    _,nn2=ref_eval(b,z,'perslot'); d_alt.append(abs(nn2-nn))
    # base check
d_full=np.array(d_full)
print(f'N={len(pos)} full-eval |engine - float ref| mean={d_full.mean():.3f} p99={np.percentile(d_full,99):.3f} max={d_full.max():.3f}')
print('worst',worst)
print(f'if pad row were added per empty slot instead of once: mean |delta nn| = {np.mean(d_alt):.1f} cp (max {np.max(d_alt):.0f})')
pcs=[len(b.piece_map()) for b in pos]; print('piece count distribution min/median/max',min(pcs),int(np.median(pcs)),max(pcs))

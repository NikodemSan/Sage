"""Re-export the final checkpoint, verify optimizer and score both preselected contrasts."""
from pathlib import Path
import json, sys, tempfile
import train_cuda as t
import parity, torch, numpy as np, chess, zboard as zb
R=t.ROOT
F=R/'fast'
O=R.parent/'net4-data-rebuild'
epochs=int(sys.argv[1])
run=F/f'run-{epochs}'
s=t.read(run/'status.json')
lock=t.sha(F/'ready.json')+'-epochs-'+str(epochs)
assert s['state']=='complete' and s['step']==s['total']==49536*epochs and s['lock']==lock
assert t.read(F/'ready.json')['parent']==t.sha('ready.json')
for root in (R,F):
    for f,h in t.read(root/'ready.json')['files'].items():assert t.sha(root/f)==h,f
ck=torch.load(run/'resume.pt',weights_only=True,map_location='cpu')
assert (ck['epoch'],ck['index'],ck['step'])==(epochs,0,s['step']) and ck['history']==s['history'] and ck['lock']==lock
assert len(ck['optimizer']['state'])==4 and all(int(v['step'])==s['step'] for v in ck['optimizer']['state'].values())
assert all(torch.isfinite(x).all() for x in ck['model'].values())
net=t.nc.SageNet(kb=16,hidden=512)
net.load_state_dict(ck['model'])
exports={}
for ep in range(1,epochs+1):
    path=run/f'epoch-{ep}.npz'
    with np.load(path,allow_pickle=False) as z:
        meta=json.loads(str(z['metadata']))['training']
        assert meta['steps']==ep*49536 and meta['loss']==s['history'][ep-1] and meta['recipe']==lock
    exports[path.name]=t.sha(path)
    assert f'export {path.name} {exports[path.name]}' in (run/'training.log').read_text()
assert s['engine_check']['sha256']==t.sha(path) and s['engine_check']['exact']==837
with tempfile.TemporaryDirectory(dir=run) as temp:
    p=Path(temp)/'audit.npz'
    bound=t.nc.export_npz(net,p)
    assert bound<32767
    z=dict(np.load(p,allow_pickle=False))
    primary=dict(np.load(path,allow_pickle=False))
    for k in ['w1','w2','b1','b2','mg','eg']:assert np.array_equal(z[k],primary[k]),k
game=t.read('test.json')
keys=[(r['source'],r['cpu'],r['game']) for r in game]
u=sorted(set(keys))
ix=np.array([u.index(k) for k in keys])
sizes=np.bincount(ix)
rng=np.random.default_rng(151226)
samples=rng.integers(len(u),size=(10000,len(u)))
def ci(d):
    means=np.bincount(ix,weights=d)[samples].sum(1)/sizes[samples].sum(1)
    return [float(d.mean()),*np.quantile(means,[.025,.975]).tolist()]
pcs=np.full((len(game),32),768,dtype=np.int64)
counts=[];kings=[];stm=[];half=[];mat=[]
for i,r in enumerate(game):
    b=chess.Board(r['fen'])
    p=[(pc.piece_type-1+6*int(not pc.color))*64+sq for sq,pc in b.piece_map().items()]
    pcs[i,:len(p)]=p
    counts.append(len(p))
    kings.append([b.king(True),b.king(False)])
    stm.append(int(not b.turn))
    half.append(b.halfmove_clock)
    mat.append(208+sum(int(zb.PIECE_VAL[q//64+1]) for q in p if q//64%6!=5)//120)
target=np.array([r['cp'] for r in game])
sigmoid=lambda x:1/(1+np.exp(-x/400))
scores={};prev={}
ref=O/'fast/run/epoch-4.npz'
assert t.sha(ref)=='e6ddee59172260668b4bb16c4a2ec58bb2e718eb93fb973739431511354b3194'
assert epochs==4
small=R.parent/'net4-scale812/fast/run-4/epoch-4.npz'
assert t.sha(small)=='9e1c1eb0c2ecd174b3b38571e4be5d815ce6d707798af309b3e3913533beedc4'
wide=R.parent/'net4-width512/fast/run-4/epoch-4.npz'
assert t.sha(wide)=='04384baf00ee8e6cd9b7362168939c95d9a13893fdc8fe68425a2a5cbdd01982'
arms={'epoch4':ref,'h256_812m':small,'h512_812m':wide,'h512_phase':path}
for tag,p in arms.items():
    parity_check=parity.measure(p)
    z=dict(np.load(p,allow_pickle=False))
    y=t.nc.np_eval(z,pcs,np.array(stm),np.array(kings))*np.array(mat)//256
    y=np.clip(y-y*np.array(half)//212,-20000,20000)
    mae=abs(y-target)
    sq=(sigmoid(y)-sigmoid(target))**2
    assert parity_check['exact']==len(game) and abs(parity_check['mae']-mae.mean())<1e-10
    by_material={}
    for lo,hi in [(7,8),(9,20),(21,32),(7,13),(14,15),(14,32)]:
        mask=(np.array(counts)>=lo)&(np.array(counts)<=hi)
        by_material[f'{lo}-{hi}']=dict(n=int(mask.sum()),mae=float(mae[mask].mean()))
    delta={k:dict(mae=ci(mae-v[0]),sigmoid_mse=ci(sq-v[1])) for k,v in prev.items()}
    scores[tag]=dict(**parity_check,by_material=by_material,delta=delta,per_row=y.tolist())
    prev[tag]=(mae,sq)
    print(tag,parity_check,delta,flush=True)
t.atomic(run/'verified.json',dict(steps=s['step'],history=s['history'],lock=lock,exports=exports,optimizer=t.sha(run/'resume.pt'),
       log=t.sha(run/'training.log'),groups=len(u),contrasts='candidate minus comparator, mean and 95 pct bootstrap interval',scores=scores))

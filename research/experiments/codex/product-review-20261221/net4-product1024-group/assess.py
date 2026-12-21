"""Re-export the final checkpoint, verify optimizer and score the preselected contrasts."""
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
net=t.nc.SageNet(kb=8,hidden=1024)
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
ref=R.parent/'net4-product1024/fast/run-4/epoch-4.npz'
prior=ref.parent/'verified.json'
assert t.sha(ref)=='b79b436f52db150db3ebed71172d80c88e9c16dee2babf6f78708534df212bd2' and t.sha(prior)=='283e5fecc342e3b465b7de7ab5ca7f031bcfb5d19b3670d65acfb6655e06e242' and epochs==4
original=t.read(prior)['scores']['product1024']
assert original['sha256']==t.sha(ref)
arms={'product1024':ref,'group1024':path}
for tag,p in arms.items():
    # The trial's compiled zeval is specific to Group 1024. Reconstruct the reference
    # independently and compare every score with the original runtime record.
    parity_check=({k:original[k] for k in ('positions','exact','sha256','mae','median_ae','mse')}
                  if tag=='product1024' else parity.measure(p))
    z=dict(np.load(p,allow_pickle=False))
    y=t.nc.np_eval(z,pcs,np.array(stm),np.array(kings))*np.array(mat)//256
    y=np.clip(y-y*np.array(half)//212,-20000,20000)
    if tag=='product1024':assert y.tolist()==original['per_row']
    mae=abs(y-target)
    sq=(sigmoid(y)-sigmoid(target))**2
    assert parity_check['exact']==len(game) and abs(parity_check['mae']-mae.mean())<1e-10
    by_material={}
    for lo,hi in [(7,8),(9,20),(21,32)]:
        mask=(np.array(counts)>=lo)&(np.array(counts)<=hi)
        by_material[f'{lo}-{hi}']=dict(n=int(mask.sum()),mae=float(mae[mask].mean()))
    delta={k:dict(mae=ci(mae-v[0]),sigmoid_mse=ci(sq-v[1])) for k,v in prev.items()}
    scores[tag]=dict(**parity_check,by_material=by_material,delta=delta,per_row=y.tolist())
    prev[tag]=(mae,sq)
    print(tag,parity_check,delta,flush=True)
t.atomic(run/'verified.json',dict(steps=s['step'],history=s['history'],lock=lock,exports=exports,optimizer=t.sha(run/'resume.pt'),
       log=t.sha(run/'training.log'),groups=len(u),contrasts='candidate minus comparator, mean and 95 pct bootstrap interval',scores=scores))

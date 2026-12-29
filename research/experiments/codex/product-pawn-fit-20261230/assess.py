"""Re-export the final checkpoint, verify optimizer and check the packed score."""
from pathlib import Path
import json, sys, tempfile
sys.path.insert(0,str(Path(__file__).resolve().parent))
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
assert len(ck['optimizer']['state'])==5 and all(int(v['step'])==s['step'] for v in ck['optimizer']['state'].values())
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
final=parity.measure(path)
assert final==s['engine_check'] and epochs==4
result=dict(lock=lock,exports=exports,steps=s['step'],history=s['history'],bound=bound,parity=final,
            contact_rms=float(ck['model']['coverage'].square().mean().sqrt()),optimizer_steps=s['step'])
assert result['contact_rms']>0
t.atomic(run/'verified.json',result)
print(result)

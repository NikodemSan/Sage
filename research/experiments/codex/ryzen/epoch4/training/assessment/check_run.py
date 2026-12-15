"""Verify the locked experiment, exports, optimizer cursor, and independently reproducible results."""
from pathlib import Path
import json,hashlib,math,sys,statistics
H=Path(__file__).resolve().parent
R=H.parent
run=R/'fast/run'
sys.path.insert(0,str(R))
import train_cuda as t
import torch
import numpy as np
s=t.read(run/'status.json')
assert s['state']=='complete' and s['step']==s['total']==49536
lock=t.read(R/'fast/ready.json')
assert s['lock']==t.sha(R/'fast/ready.json')=='132e45a026469eb302c6c352aca796dc96e92ea0014dd155908ea154cb1d622a'
assert t.sha(R/'ready.json')==lock['parent']
for d,m in [(R,t.read(R/'ready.json')),(R/'fast',lock)]:
    for f,h in m['files'].items():assert t.sha(d/f)==h,f
expected=sorted({1}|set(range(64,49537,64))|set(range(516,49537,516)))
observed=[]
exports={}
for line in (run/'training.log').read_text().splitlines():
    if line.startswith('export '):
        _,name,sha=line.split()
        assert name not in exports and sha==t.sha(run/name)
        exports[name]=sha
    else:
        i,total,loss,speed=line.split()
        assert total=='49536' and math.isfinite(float(loss)) and int(speed)>0
        observed.append(int(i))
assert observed==expected and len(exports)==4
ck=torch.load(run/'resume.pt',weights_only=True,map_location='cpu')
assert (ck['epoch'],ck['index'],ck['step'])==(4,0,49536) and ck['history']==s['history'] and ck['lock']==s['lock']
assert len(ck['optimizer']['state'])==4 and all(int(part['step'])==49536 for part in ck['optimizer']['state'].values())
assert all(torch.isfinite(x).all() for x in ck['model'].values())
net=t.nc.SageNet()
net.load_state_dict(ck['model'])
import tempfile
with tempfile.TemporaryDirectory(dir=H) as temp:
    p=Path(temp)/'audit.npz'
    bound=t.nc.export_npz(net,p)
    z=dict(np.load(p,allow_pickle=False))
    primary=dict(np.load(run/'epoch-4.npz',allow_pickle=False))
    for key in ['w1','w2','b1','b2','mg','eg']:assert np.array_equal(z[key],primary[key]),key
w=z['w1'].astype(np.int64)
safe=int((abs(w[-1])+32*abs(w[:-1]).max(axis=0)).max())
assert safe<32767 and bound<32767
elapsed=s['updated']-t.read(run/'launch.json')['launched']
results=dict(launch_to_complete=elapsed,throughput_including_startup=49536*16384/elapsed,positions=49536*16384,
    logs=len(observed),step=ck['step'],epochs=ck['epoch'],exports=exports,max_accum_bound=safe,optimizer_sha256=t.sha(run/'resume.pt'),
    training_log=t.sha(run/'training.log'),status=t.sha(run/'status.json'),lock=s['lock'],checked_by=t.sha(Path(__file__)))
t.atomic(H/'run-check.json',results)
print(json.dumps(results,indent=2))

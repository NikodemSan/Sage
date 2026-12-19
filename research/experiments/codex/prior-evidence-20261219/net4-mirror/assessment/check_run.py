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
assert s['lock']==t.sha(R/'fast/ready.json')=='0af40842f9daaec93f5504d7b732e12c0d9329448ceaf1ba333b67635e17b188'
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
    elif line[0].isdigit():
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
deployed=R/'export/weights.npz'
assert t.sha(deployed)==s['engine_check']['sha256']
runtime=dict(np.load(deployed))
for key in ['w2','b1','b2','mg','eg']: assert np.array_equal(z[key],runtime[key])
assert np.array_equal(z['b1'],runtime['w1'][-1])
for k in range(64):
    rank,file=divmod(k,8)
    idx=4*(rank//2)+file//2
    start=(2*(rank//2)+min(file,7-file)//2)*768
    view=z['w1'][start:start+768].reshape(12,8,8,256)
    if file>=4:view=view[:,:,::-1,:]
    assert np.array_equal(view.reshape(768,256),runtime['w1'][idx*768:(idx+1)*768])
elapsed=s['updated']-t.read(run/'launch.json')['launched']
results=dict(verified_king_squares=64,expanded_sha256=t.sha(deployed),launch_to_complete=elapsed,throughput_including_startup=49536*16384/elapsed,positions=49536*16384,
    logs=len(observed),step=ck['step'],epochs=ck['epoch'],exports=exports,max_accum_bound=safe,optimizer_sha256=t.sha(run/'resume.pt'),
    training_log=t.sha(run/'training.log'),status=t.sha(run/'status.json'),lock=s['lock'],checked_by=t.sha(Path(__file__)))
t.atomic(H/'run-check.json',results)
print(json.dumps(results,indent=2))

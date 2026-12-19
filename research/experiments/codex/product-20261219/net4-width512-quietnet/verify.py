import hashlib,sys,json
from pathlib import Path
import numpy as np,torch
from train import Policy,sha
d=json.loads(Path('result.json').read_bytes())
s=torch.load('resume.pt',map_location='cpu',weights_only=False)
assert d['n']==s['step']==12288 and d['rows']==100663296
for k,m in s['pin'].items():assert d[k]==m
for f,h in d['files'].items(): assert sha(f)==h
for p in s['opt']['state'].values():assert p['step'].item()==12288
net=Policy()
net.load_state_dict(s['net'])
z=np.load('epoch4.npz')
assert d['sha']==sha('epoch4.npz')
for key,m in zip(['w','b','head','bias'],[net.encoder.weight.T,net.encoder.bias,net.output.weight,net.output.bias]):
    assert np.array_equal(z[key],m.detach().numpy()) and np.isfinite(z[key]).all()
a=np.load('policy.npz')
bound=int(np.max(abs(a['w'])).item())*32+int(np.max(abs(a['b'])).item())
b2=int(np.max(abs(a['head'])).item())*64*2048+int(np.max(abs(a['bias'])).item())
assert bound<2**31 and 2*b2<2**31
print(dict(step=d['n'],hash=sha('epoch4.npz'),policy=sha('policy.npz'),bound=bound,sum_bound=2*b2))
r=json.loads(Path('metrics.json').read_bytes())
assert sha('policy.npz')==r['policy']
assert abs(r['fp'][2]-r['deployed'][2])<.01
print('Verified')

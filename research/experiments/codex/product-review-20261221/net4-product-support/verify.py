"""Independently verify support, including structurally invalid rows and call-level unions."""
from pathlib import Path
import json,hashlib,os
os.environ['OPENBLAS_NUM_THREADS']='1'
import numpy as np
R=Path(__file__).resolve().parent
D=R.parent
x=json.loads((R/'report.json').read_bytes())
for rel,h in x['files'].items():
    if rel.endswith('.zst'):continue # already checked on read
    assert hashlib.sha256((D/rel).read_bytes()).hexdigest()==h
t=dict(np.load(R/'calls.npz'));raw=dict(np.load(R/'sample.npz'))
y=t['calls']
sizes=raw['population'].sum(0)
f=raw['counts'].sum(0)
zero=set(np.flatnonzero(f.sum(0)==0).tolist())
impossible=set()
for k in range(6144):
    b=k//768;piece=(k//64)%12;sq=k%64
    if (piece%6==0 and sq//8 in [0,7]) or (piece==5 and b!=((sq//8)//2)*2+int(sq%8>=4)):
        impossible.add(k)
assert impossible==zero and len(zero)==704
assert np.all(f.sum(0)%1==0)
assert list(f.sum(1))==[2*sum(k*int(sizes[k]) for k in range(l,r)) for l,r in ((0,9),(9,21),(21,29),(29,33))]
ids=t['any'];idx=t['any_start']
r=np.minimum.reduceat(f.sum(0)[ids],idx[:-1])*48
p=np.empty_like(r)
for i,row in enumerate(y):
    band=sum(row[2]>threshold for threshold in [8,20,28])
    z=ids[idx[i]:idx[i+1]]
    p[i]=int(f[band,z].min())*48
    for kind in ('root','played','nominated','added','different'):
        q=t[kind+'_start']
        assert np.isin(t[kind][q[i]:q[i+1]],z).all()
pc=y[:,2];focus=(pc>=21)&(pc<=28)
masks={'all':pc>0,'events':y[:,3]==1,'persist':y[:,4]==1,'21-28':focus,
   'events21':focus&(y[:,3]==1),'persist21':focus&(y[:,4]==1),'other21':focus&(y[:,4]==0)&(y[:,5]==1)}
for label,val in [('full',r),('by_phase',p)]:
    for lim in [0,1000,10000,100000]:
        for k,mask in masks.items():
            assert [int((val[mask]<=lim).sum()),int(mask.sum())]==x['coverage'][label]['any'][str(lim)][k][:2]
ph=np.flatnonzero((p<=10000)&masks['events21'])
summary={'impossible':len(impossible),'possible':6144-len(impossible),'minimumSample':int(f.sum(0)[f.sum(0)>0].min()),
   'population':[int(sizes[:9].sum()),int(sizes[9:21].sum()),int(sizes[21:29].sum()),int(sizes[29:].sum())],
   'flaggedPhaseRare':y[ph].tolist(),'minimumFull':{k:int(r[v].min()) for k,v in masks.items()},
   'uniqueRounds':len(np.unique(y[:,0])),'report':hashlib.sha256((R/'report.json').read_bytes()).hexdigest()}
with (R/'verified.json').open('x') as w:json.dump(summary,w,indent=1)
print(summary)

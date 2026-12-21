"""Recount the choices and verify contacts independently of the sparse matrix."""
from pathlib import Path
import numpy as np,hashlib,json
import probe as p
R=p.R
q=p.q
x=p.read(R/'result.json')
for f,h in x['inputs'].items():assert p.digest(R.parent/f)==h
for f,h in x['outputs'].items():assert p.digest(R/f)==h
a=dict(np.load(R/'holdout.npz'));weights=dict(np.load(R/'fit.npz'))
rows,z,pc=q.inputs();rows=rows[837:]
static=np.r_[z['parent_teacher'],z['parent_holdout']].reshape(-1,2)
assert np.array_equal(a['parent'],static[:,1].astype(np.int64)-static[:,0])
assert len(a['geometry'])==101954 and all(np.isfinite(v).all() for v in a.values())
probe=np.r_[np.arange(0,1536,5),np.arange(1536,101954,139)]
diff=0.
for i in probe:
    left=p.boardkeys(rows[2*i]);right=p.boardkeys(rows[2*i+1])
    for k,w in weights.items():
        def term(c):
            return sum(z*w[j] for j,z in c.items() if j<len(w))
        score=(1.+w[0]/128.)*a['parent'][i]+term(right)-term(left)
        diff=max(diff,float(abs(a[k][i]-score)))
assert diff<1e-8
for name,key,sl in [('archive','archive',slice(1536,None)),('500k','sf18_hi',slice(0,1536)),('120k','sf18_lo',slice(0,1536))]:
    t=np.clip(np.diff(z[key].reshape(-1,2).astype(np.int64),axis=1).ravel(),-300,300)
    loss={}
    for arm,v in a.items():
        y=v[sl]
        loss[arm]=np.where(y*t<0,np.abs(t),np.where(y==0,np.abs(t)/2,0))
        for band,mask in [('all',pc[sl]>=0),('7-20',pc[sl]<21),('21-28',(pc[sl]>20)&(pc[sl]<29)),('29-32',pc[sl]>=29)]:
            row=x['analysis'][name][band][arm]
            assert row['n']==int(mask.sum()) and row['cost']==float(loss[arm][mask].mean())
            for other,delta in row['gain'].items():
                assert delta['mean']==float((loss[other][mask]-loss[arm][mask]).mean())
g=lambda label,panel,base:x['analysis'][label][panel]['geometry']['gain'][base]
P=g('archive','all','placement')
C=g('archive','all','counts')
ok=(P['mean']>=.23 and P['ci'][0]>0 and C['mean']>=.10 and C['ci'][0]>0
    and g('archive','all','parent')['mean']>0 and g('archive','21-28','placement')['mean']>0
    and g('500k','all','placement')['mean']>=-.30)
assert ok==x['eligible'] and all(s['residual']<2e-6 for s in x['solver'].values())
out=dict(probe_pairs=len(probe),maximum_error=diff,verified=len(pc),eligible=ok,
    result=p.digest(R/'result.json'),script=p.digest(Path(__file__)))
p.write(R/'verified.json',out)
print(out)

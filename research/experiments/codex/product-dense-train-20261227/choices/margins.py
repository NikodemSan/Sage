"""Descriptive only. No model tuning, selection or change to the match rule."""
from pathlib import Path
import json, hashlib, os
for key in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS'):
    os.environ[key]='1'
import numpy as np
r=Path(__file__).resolve().parent
h=r.parent.parent/'product-panel-review-20261227'
def check(file,expected):
    assert hashlib.sha256(file.read_bytes()).hexdigest()==expected
def read(file):
    return json.loads(file.read_bytes())
meta=read(h/'sources.json')
check(h/'panels.npz',meta['outputs'])
check(r/'graded.json',read(r/'audit.json')['comparison'])
check(r/'decisions.npz',read(r/'graded.json')['matched'])
with np.load(h/'panels.npz',allow_pickle=False) as z, np.load(r/'decisions.npz',allow_pickle=False) as w:
    scores=dict(zip(meta['order'],z['scores'].astype('i8'),strict=True))
    assert np.array_equal(scores['product'],w['base'])
    scores['dense']=w['trial'].astype('i8')
    result={}
    for panel in ('archive','120k','500k','primary','eligible','quiet_deep'):
        i,gap,groups,pc=z[panel].astype('i8').T
        evidence=w[panel+'_evidence']
        assert np.array_equal(evidence[:,4:],z[panel][:,1:])
        errors={}
        magnitude={"teacher":float(np.mean(abs(gap)))}
        for name,y in scores.items():
            delta=np.clip(y[i+1]-y[i],-300,300)
            magnitude[name]=float(np.mean(abs(delta)))
            errors[name]=abs(delta-gap)
            assert np.array_equal(errors[name],abs(np.clip(y[i]-y[i+1],-300,300)+gap))
        for j,name in enumerate(('product','dense')):
            assert np.array_equal(evidence[:,2*j:2*j+2],scores[name][np.column_stack((i,i+1))])
        diff=errors['product']-errors['dense']
        labels,idx=np.unique(groups,return_inverse=True)
        count=np.bincount(idx)
        sums=np.bincount(idx,weights=diff)
        assert count.sum()==len(i) and sums.sum()==diff.sum()
        rng=np.random.default_rng(27122617)
        draws=[]
        for k in range(80):
            ids=rng.integers(0,len(labels),(250,len(labels)))
            draws.extend(sums[ids].sum(1)/count[ids].sum(1))
        ci=np.percentile(draws,[2.5,97.5]).tolist()
        result[panel]=dict(mean_abs_gap=magnitude,n=len(i),groups=len(labels),mae={k:float(v.mean()) for k,v in errors.items()},
                           saved=float(diff.mean()),interval=ci)
        print(panel,[round(magnitude[x],2) for x in ('teacher','product','dense')])
out=r/'gap-summary.json'
prior=read(r/'margins.json')
assert all({k:v for k,v in a.items() if k!='mean_abs_gap'}==prior[p] for p,a in result.items())
data=(json.dumps(result,sort_keys=True,indent=1)+'\n').encode()
if not out.exists():
    with out.open('xb') as f:f.write(data)
assert out.read_bytes()==data

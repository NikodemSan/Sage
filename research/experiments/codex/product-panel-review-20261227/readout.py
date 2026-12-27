"""Recompute comparisons from the portable archive, with nothing but NumPy."""
from pathlib import Path
import hashlib, json,os
for k in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS'):os.environ[k]='1'
import numpy as np
R=Path(__file__).resolve().parent
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
read=lambda p:json.loads(p.read_bytes())
SEED=27122611
VERSUS={'epoch4':'net4','scaled':'epoch4','wide':'epoch4','product':'wide',
        'double':'product','cross':'product','shared':'product'}

def store(n,obj):
    p=R/n
    data=(json.dumps(obj,sort_keys=True,indent=1,allow_nan=False)+'\n').encode()
    if not p.exists():
        with p.open('xb') as f:f.write(data)
    assert p.read_bytes()==data

def priced(v1,v2,teacher):
    # Root prefers lower opponent evaluation. Root truth for move two relative to one.
    gain=-teacher
    chosen=np.where(v1<v2,0,np.where(v1>v2,gain,gain/2))
    return np.maximum(gain,0)-chosen

def summarize(d,mask,group):
    x=d[mask].astype(float)
    labels,keys=np.unique(group[mask],return_inverse=True)
    n=len(labels)
    values=np.bincount(keys,weights=x)
    count=np.bincount(keys)
    assert len(x)==count.sum() and x.sum()==values.sum()
    rng=np.random.default_rng(SEED)
    ci=[]
    for _ in range(40):
        draws=rng.integers(0,n,(500,n))
        ci.append(values[draws].sum(1)/count[draws].sum(1))
    return dict(n=len(x),groups=n,saved=float(x.mean()),interval=np.percentile(np.concatenate(ci),[2.5,97.5]).tolist(),
                better=int((x>0).sum()),worse=int((x<0).sum()),
                right=int((values>0).sum()),wrong=int((values<0).sum()))

def main():
    meta=read(R/'sources.json')
    assert __debug__ and sha(R/'panels.npz')==meta['outputs'] and sha(R/'review.py')==meta['code']
    with np.load(R/'panels.npz',allow_pickle=False) as z:a=dict(z)
    scores=dict(zip(meta['order'],a['scores'].astype(np.int64),strict=True))
    assert set(scores)==set(VERSUS)|{'net4'} and a['scores'].shape==(8,218271)
    protected={}
    n=a['protected_pieces']
    for model,y in scores.items():
        diff=np.abs(y[:837]-a['protected_cp'])
        protected[model]=dict(all=float(diff.mean()),middle=float(diff[(n>=21)&(n<=28)].mean()))
    costs={}
    contrasts={name:{} for name in VERSUS}
    for panel,m in [('archive',100418),('120k',1536),('500k',1536),('primary',4794),('eligible',6763),('quiet_deep',360)]:
        start,gap,groups,pc=a[panel].T
        assert len(start)==m==len(np.unique(start)) and np.all(np.abs(gap)<=300)
        assert np.all((7<=pc)&(pc<=32)) and np.all(start%2==1)
        all_cost={}
        for name,y in scores.items():
            first,second=y[start],y[start+1]
            cost=priced(first,second,gap)
            assert np.array_equal(cost,priced(second,first,-gap))
            assert np.array_equal(cost,abs(gap)*(.5-.5*np.sign((second-first)*gap)))
            all_cost[name]=cost
        costs[panel]={k:float(v.mean()) for k,v in all_cost.items()}
        for model,ref in VERSUS.items():
            diff=all_cost[ref]-all_cost[model]
            out={}
            for label,mask in [('all',pc>=7),('middle',(pc>=21)&(pc<=28))]:
                out[label]=summarize(diff,mask,groups)
            contrasts[model][panel]=out
    assert abs(costs['primary']['product']-4.629119733)<.000001
    assert abs(costs['archive']['product']-11.6114591)<.000001
    for name,ref in VERSUS.items():
        show=lambda key:round(contrasts[name][key]['all']['saved'],4)
        x=contrasts[name]['primary']['all']
        print(name,ref,*[show(key) for key in costs],[round(v,4) for v in x['interval']])
    store('readout.json',dict(code=sha(R/'readout.py'),sources=sha(R/'sources.json'),seed=SEED,protected=protected,
                             base=VERSUS,costs=costs,contrasts=contrasts))
if __name__=='__main__':main()

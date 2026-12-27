"""Portable cross-check and a descriptive assessment of decision pricing."""
import hashlib,json,os
from pathlib import Path
for k in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS'):os.environ[k]='1'
import numpy as np
root=Path(__file__).resolve().parent
digest=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
read=lambda n:json.loads((root/n).read_bytes())

def cost(a,b,delta):
    # Simple branch-based counting. Units of half a centipawn.
    if a==b:return abs(delta)
    if a<b:return max(-2*delta,0)
    return max(2*delta,0)

def main():
    assert __debug__
    s=read('sources.json')
    r=read('readout.json')
    for n,d in [('sources.json',r['sources']),('panels.npz',s['outputs']),('readout.py',r['code']),('review.py',s['code'])]:
        assert digest(root/n)==d
    with np.load(root/'panels.npz',allow_pickle=False) as z:arrays=dict(z)
    pred=dict(zip(s['order'],arrays['scores'].astype(np.int64),strict=True))
    out={}
    for kind in ('primary','eligible','quiet_deep','archive','120k','500k'):
        index,delta,groups,pc=arrays[kind].astype(np.int64).T
        assert np.all(index+1<pred['product'].size)
        costs={}
        for name,vals in pred.items():
            a=vals[index].tolist()
            b=vals[index+1].tolist()
            d=delta.tolist()
            f=np.array([cost(i,j,k) for i,j,k in zip(a,b,d)])
            assert (f>=0).all() and f.sum()/(2*len(d))==r['costs'][kind][name]
            costs[name]=f
        cases={}
        for name,ref in r['base'].items():
            saved=costs[ref]-costs[name]
            for sub,sel in [('all',pc!=0),('middle',(21<=pc)&(pc<=28))]:
                u=saved[sel]
                z=r['contrasts'][name][kind][sub]
                assert z['n']==len(u) and z['saved']==u.sum()/(2*len(u))
                assert z['better']==(u>0).sum() and z['worse']==(u<0).sum()
                ns=np.bincount(groups[sel])
                ws=np.bincount(groups[sel],weights=u)
                mask=ns>0
                assert z['groups']==mask.sum()
                labels=np.flatnonzero(mask)
                rng=np.random.default_rng(r['seed'])
                values=[]
                for i in range(100):
                    draw=rng.choice(labels,(200,len(labels)))
                    values.extend(.5*ws[draw].sum(1)/ns[draw].sum(1))
                assert np.allclose(z['interval'],np.percentile(values,[2.5,97.5]),rtol=0,atol=1e-12)
            cases[name]=int(np.count_nonzero(saved))
        out[kind]=dict(ties=int((delta==0).sum()),n=len(delta),median_price=float(np.median(abs(delta))),
            mean_price=float(abs(delta).mean()),nonzero_differences=cases)
    for high,low in [('500k','120k'),('quiet_deep','primary')]:
        x,g,ids,pc=arrays[high].T
        idx=np.searchsorted(arrays[low][:,0],x)
        xx,old,ii,n=arrays[low][idx].T
        assert np.array_equal(np.stack((xx,ii,n)),np.stack((x,ids,pc)))
        out[high]['repriced']=dict(from_panel=low,strict_reversals=int(((g*old)<0).sum()),
            either_tied=int(((g*old)==0).sum()),same_direction=int(((g*old)>0).sum()))
        # Exploratory only, deeper rows from games were chosen using the first grades.
        for name,ref in r['base'].items():
            change=(np.sign(pred[name][x+1]-pred[name][x])-np.sign(pred[ref][x+1]-pred[ref][x]))*.5
            assert float((change*g).mean())==r['contrasts'][name][high]['all']['saved']
            out[high]['repriced'][name]=[float((change*q).mean()) for q in (old,g)]
    out['audit']=digest(root/'audit.py')
    out['report']=digest(root/'readout.json')
    path=root/'audit.json'
    if not path.exists():
        with path.open('xb') as f:f.write((json.dumps(out,indent=1,sort_keys=True)+'\n').encode())
    assert read('audit.json')==out
    print('84 cost contrasts and intervals verified.')
    for k in ['primary','500k','quiet_deep']:print(k,out[k])

if __name__=='__main__':main()

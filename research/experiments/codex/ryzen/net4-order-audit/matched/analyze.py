from base import *
import numpy as np
for f,h in read(R/'freeze.json').items():assert sha(R/f)==h
cases=read(R/'cases.json')
C=[];F=[];N=[];ids=[];hashes={}
for i,c in enumerate(cases):
    path=R/f'raw/{i:03}.json'
    a=read(path)
    hashes[path.name]=sha(path)
    assert a['id']==i and a['its']==c['its']
    f=np.array(a['rows'],dtype=np.int64).reshape(-1,14)
    assert (f[:,5:8]==f[:,11:14]).all() and len(f)==a['counts'][-1]
    C.append(a['counts']);F.extend(f);ids.extend([i]*len(f))
    N.append(c['its'][-1]['nodes'])
F=np.array(F);C=np.array(C);N=np.array(N)
ids=np.array(ids)
fam,idx=np.unique([c['eco'][:2] for c in cases],return_inverse=True)
def subset(mask):
    f=F[mask]
    a=f[:,5]>=0;b=f[:,8]>=0
    saving=f[:,6]-f[:,9]
    return dict(pairs=len(f),baseline=int(f[:,6].sum()),alternate=int(f[:,9].sum()),saved=int(saving.sum()),
        oneMove=[int((a&(f[:,7]==1)).sum()),int((b&(f[:,10]==1)).sum())],
        cutGained=int((b&~a).sum()),cutLost=int((a&~b).sum()),
        bothCut=int((a&b).sum()),neitherCut=int((~a&~b).sum()),
        sameBoundSaved=int(saving[a==b].sum()),sameScore=int((f[:,5]==f[:,8]).sum()),sameScoreSaved=int(saving[f[:,5]==f[:,8]].sum()),
        savedByOutcome=[int(saving[u].sum()) for u in [a&b,~a&~b,~a&b,a&~b]])
out=dict(counts=C.sum(0).tolist(),nodes=int(N.sum()),families=len(fam),hashes=hashes)
for label,mask in [('all',F[:,1]>0),('d12',F[:,1]<=2),('d35',F[:,1]>=3)]:
    out[label]=subset(mask)
rng=np.random.default_rng(141224)
rep=rng.multinomial(len(fam),np.ones(len(fam))/len(fam),size=10000)
def sums(v):return np.bincount(idx,weights=v)
for label,m in [('total',F[:,1]>0),('sameBound',(F[:,5]>=0)==(F[:,8]>=0)),('sameScore',F[:,5]==F[:,8])]:
    d=np.bincount(ids,weights=m*(F[:,6]-F[:,9]),minlength=len(cases))*16
    u=rep@sums(d)
    out[label+'Estimate']=dict(share=d.sum()/N.sum(),ci=np.percentile(u/(rep@sums(N)),[2.5,97.5]).tolist(),
        savedPerCheck=d.sum()/C[:,0].sum(),perAllSee=d.sum()/(C[:,0]+C[:,2]).sum(),
        better=int((d>0).sum()),worse=int((d<0).sum()),familyBetter=int((sums(d)>0).sum()),familyWorse=int((sums(d)<0).sum()))
out['primeCount']=sum(len(read(f)['prime']) for f in (R/'raw').glob('*.json'))
save(R/'summary.json',out)
del out['hashes']
print(json.dumps(out))


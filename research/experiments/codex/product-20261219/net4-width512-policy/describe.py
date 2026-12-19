from pathlib import Path
import json,numpy as np
def union(lo,hi):
    if len(lo)==0:return 0
    idx=np.argsort(lo)
    l,r=lo[idx],hi[idx]
    c=np.maximum.accumulate(r)
    return int(c[0]-l[0]+(c[1:]-np.maximum(c[:-1],l[1:])).clip(min=0).sum())
out=[]
for i in range(48):
    z=np.load('raw%02d.npz'%i)
    n=int(z['nodes'])
    r=z['ranges']
    for d in (1,2,3,4,5,6,8,10):
        a=r[r[:,0]>=d]
        b=a[(a[:,2]>=0)&(a[:,4]<88000000)]
        before=union(a[:,1],a[:,3])
        hist=union(b[:,2],b[:,3])
        count=z['counts'][:,d:].sum(1).tolist()
        assert 0<=hist<=before<=n and count[4]>=len(a)
        out.append(dict(i=i,d=d,n=n,before=before,hist=hist,late=len(a),**dict(zip(['loops','lists','qtried','htried','cutoffs'],count))))
Path('budget.json').write_text(json.dumps(out,indent=1))
print('d,nodes,loops,lists,qtried,htried,qcutoffs,late,%late,%touched,%history only,ms/qtried allowed at 800knps')
for d in sorted(set(r['d'] for r in out)):
    a=[r for r in out if r['d']==d]
    n,l,m,q,h,c,x,b,z=[sum(r[k] for r in a) for k in ('n','loops','lists','qtried','htried','cutoffs','late','before','hist')]
    print(d,n,l,m,q,h,c,x,*[round(v,3) for v in [100*x/c,100*b/n,100*z/n,1000*b/800000/q]])
    if d==2:
        for t in [a[:24],a[24:]]:
            print('   group',t[0]['i'],sum(r['before'] for r in t)/sum(r['n'] for r in t),np.median([r['before']/r['n'] for r in t]))

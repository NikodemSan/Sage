"""One shallow treatment-effect tree. Split discovery and leaf estimation use disjoint FENs."""
from build import HERE, sha, BOOK
import json, numpy as np
DATA=HERE/'data'
PRICE=360.
CAP=96
NAMES=['depth','red','left','legal','history','gap','correction','improving','cut','tt_noisy','tt_pv','priority']
CUTS=[[4,5,6,7],[1,2,3,4],[1,2,3,4],[2,3,5,8,12,18],
      [-8000,-4000,-1500,-1,2000,5000,8000],[ -80,-30,-1,15,40,80,150],[5,15,30,60]]+[[0]]*5
def read(lo,hi):
    blocks=[]; nodes=0
    for k in range(lo,hi):
        path=DATA/f'b{k:02d}.npz'
        with np.load(path) as z:
            h=z['headers']; rows=z['rows']
        assert np.array_equal(h[:,0].astype(int), np.arange(k*30,k*30+30))
        assert h[:,5].astype(int).sum()==len(rows)
        nodes+=int(h[:,4].astype('i8').sum())
        blocks.append(rows)
    x=np.concatenate(blocks)
    d,r,m,h,g,c,f,p,t,w,s,u,b,v,ply,move=x.T
    assert ((w==np.clip(r+t,0,d-2)) & (u>=0) & (v>=0)).all()
    miss=(w>0)&(s<=0)&(b>0)
    work=u+v*((w==0)|(s>0))
    # Random assignment makes differences of arm means informative within fixed leaves.
    values=np.column_stack((d,r,d-1-r,m,h,g,c,f&1,(f>>1)&1,(f>>2)&1,(f>>3)&1,p))
    print('blocks',lo,hi,len(x),'rows',nodes,'nodes',int(miss.sum()),'misses')
    return values,t.copy(),miss.copy(),work.copy()
def utility(miss,cost):
    return PRICE*miss+np.minimum(cost,CAP)
def grow(X,arm,y,I,depth=0):
    if depth>=5 or len(I)<24000:
        return {}
    # Greedy multivariate regression on randomised action contrasts.
    # Subtract one common offset to reduce assignment noise.
    v=3*(y[I]-y[I].mean())
    z1=v*((arm[I]==-1).astype(int)-(arm[I]==0))
    z2=v*((arm[I]==1).astype(int)-(arm[I]==0))
    best=0.; rule=None
    for j,cuts in enumerate(CUTS):
        b=np.searchsorted(cuts,X[I,j])
        sizes=np.bincount(b,minlength=len(cuts)+1).cumsum()[:-1]
        valid=(sizes>=12000)&(sizes<=len(I)-12000)
        if not valid.any(): continue
        gain=np.zeros(len(cuts))
        for target in (z1,z2):
            left=np.bincount(b,weights=target,minlength=len(cuts)+1).cumsum()[:-1]
            gain[valid]+=(left[valid]-sizes[valid]*target.mean())**2 * len(I)/(sizes[valid]*(len(I)-sizes[valid]))
        k=int(np.argmax(gain))
        if gain[k]>best:
            best=gain[k]; rule=(j,cuts[k])
    if not rule: return {}
    j,cut=rule
    mask=X[I,j]<=cut
    return dict(feature=NAMES[j],cut=cut,yes=grow(X,arm,y,I[mask],depth+1),no=grow(X,arm,y,I[~mask],depth+1))
def leaves(tree,X,I):
    if 'feature' not in tree:
        yield tree,I
    else:
        mask=X[I,NAMES.index(tree['feature'])]<=tree['cut']
        yield from leaves(tree['yes'],X,I[mask])
        yield from leaves(tree['no'],X,I[~mask])
def fit():
    X,a,m,n=read(0,16)
    tree=grow(X,a,utility(m,n),np.arange(len(a)))
    X,a,m,n=read(16,32)
    y=utility(m,n)
    for leaf,I in leaves(tree,X,np.arange(len(a))):
        vals=[y[I[a[I]==j]] for j in [-1,0,1]]
        avg=np.array([v.mean() for v in vals])
        var=np.array([v.var()/len(v) for v in vals])
        # Require a 1-standard-error gain on independent positions and a material effect.
        gain=avg[1]-avg-np.sqrt(var+var[1])
        gain[1]=0.05
        if (X[I,2]==1).all(): gain[2]=-np.inf
        leaf.update(action=int(gain.argmax()-1),means=avg.round(4).tolist(),count=len(I))
    return tree
def inspect(tree):
    X,a,m,n=read(32,40)
    policy=np.zeros_like(a)
    for leaf,I in leaves(tree,X,np.arange(len(a))):
        policy[I]=leaf['action']
    policy[(policy==1)&(X[:,2]==1)]=0
    out={'action_counts':np.bincount(policy+1,minlength=3).tolist()}
    for name,sel in [('deeper',a==-1),('stock',a==0),('shallower',a==1),('learned',a==policy)]:
        out[name]=dict(rows=int(sel.sum()),miss=float(m[sel].mean()),nodes=float(n[sel].mean()),utility=float(utility(m,n)[sel].mean()))
    return out
if __name__=='__main__':
    tree=fit()
    file=HERE/'tree.json'
    file.write_text(json.dumps(tree,indent=2)+'\n',newline='\n')
    print(sha(file))
    audit=inspect(tree)
    print(audit)
    (HERE/'holdout.json').write_text(json.dumps(audit,indent=2)+'\n',newline='\n')

from pathlib import Path
import os,json,hashlib
os.environ['OPENBLAS_NUM_THREADS']='1'
import numpy as np
R=Path(__file__).resolve().parent
def read(path):return json.loads((R/path).read_bytes())
def sha(path):return hashlib.sha256((R/path).read_bytes()).hexdigest()
def save(f,o):
    with (R/f).open('x') as out:json.dump(o,out,indent=1,default=lambda x:x.tolist(),allow_nan=False)
cases=read('cases.json')
def union(a,b):
    k=b>a
    x,y=a[k],b[k]
    if len(x)==0:return 0
    order=np.argsort(x)
    ends=np.maximum.accumulate(y[order])
    return int(np.maximum(0,ends-np.maximum(x[order],np.r_[0,ends[:-1]])).sum())
def census(L):
    start,q,end,last,d,kind,n,nq,flags,ply=L.T
    cut=kind>0
    scope=(flags&3==0)&(d>=1)&(d<=5)&(q>=0)
    rows={}
    for label,mask in [('all',cut),('nonpv',cut&(flags&1==0)),('TT',kind==1),('earlyNoisy',kind==2),('quiet',kind==3),
            ('lateNoisy',kind==4),('target',scope&(kind==3)),('shallow',scope&(kind==3)&(d<=2)),('mid',scope&(kind==3)&(d>2)),
            ('deepQuiet',(kind==3)&(d>5)),('checkQuiet',(kind==3)&(flags&2!=0)),('pvQuiet',(kind==3)&(flags&1!=0))]:
        rows[label]=np.array([mask.sum(),(n[mask]==1).sum(),(nq[mask]==1).sum(),union(start[mask],end[mask]),
            union(q[mask&(kind==3)],end[mask&(kind==3)])])
    assert (end[cut]>=start[cut]).all() and (last[cut]>=end[cut]).all() and (q[kind==3]>=0).all()
    return rows,scope.sum()
def load():
    for f,h in read('freeze.json').items():assert sha(f)==h
    rows=[];samples=[];ids=[]
    for i,c in enumerate(cases):
        a=f'raw/{i:03}'
        v=read(a+'.json')
        assert v['sha']==sha(a+'.npz') and v['prime']==c['prime'] and v['its']==c['its'] and v['id']==i
        with np.load(R/(a+'.npz')) as data:
            l=data['loops'];p=data['probes']
            assert len(l)==v['loops'] and len(p)==v['samples']
            counts,nel=census(l)
            assert nel==v['eligible']==data['eligible']
            rows.append(dict(i=i,n=c['its'][-1]['nodes'],loops=len(l),eligible=nel,samples=len(p),counts=counts))
            samples.append(p);ids.extend([i]*len(p))
    p=np.vstack(samples)
    save('census.json',rows)
    return p,np.array(ids),rows

def fit(x,y):
    # ridge logistic, fixed weak penalty on standardised features, no model selection
    u=x.mean(0);s=np.maximum(1.e-6,x.std(0))
    X=np.column_stack((np.ones(len(x)),(x-u)/s))
    w=np.zeros(X.shape[1])
    pen=np.eye(len(w))*10;pen[0,0]=0
    for i in range(30):
        p=1/(1+np.exp(-np.clip(X@w,-40,40)))
        dw=np.linalg.solve((X.T*(p*(1-p)))@X+pen,X.T@(p-y)+pen@w)
        w-=dw
        if np.max(abs(dw))<1.e-8:break
    assert i<29
    return w[0]-u@(w[1:]/s),w[1:]/s

def measure(p,ids):
    use=p[:,9]>=2
    p=p[use];ids=ids[use]
    fam=np.array([cases[j]['eco'][:2] for j in ids])
    test=np.array([cases[j]['test'] for j in ids])
    depth=p[:,1]
    m=p[:,10:98].reshape(-1,4,22)
    rank=np.tile(np.arange(4),(len(p),1))
    valid=rank<p[:,9,None]
    y=(m[:,:,20]>=0)&valid
    cost=m[:,:,21]
    assert np.all(cost>=0) and not np.any((m[:,:,0]==0)&valid)
    assert set(fam[test]).isdisjoint(set(fam[~test]))
    features={}
    def context(name,x):features[name]=np.broadcast_to(x[:,None],valid.shape)
    context('depth',depth)
    context('deficit',np.clip(p[:,2],-300,300))
    context('improving',p[:,4]);context('cut',p[:,5]);context('after',p[:,3]>0)
    features['rank']=rank
    for name,k in [('main',1),('last',2),('two',3),('killer1',6),('killer2',7),('counter',8)]:features[name]=m[:,:,k]
    menus={'refit':list(features)}
    for name,k in [('three',4),('four',5),('forward',14),('edge',16),('samePiece',17)]:features[name]=m[:,:,k]
    for pt in range(1,6):features[f'piece{pt}']=m[:,:,9]==pt
    menus['cheap']=list(features)
    for name,k in [('srcThreat',10),('dstThreat',11),('defendedBefore',18)]:features[name]=m[:,:,k]
    menus['attacks']=list(features)
    features['check']=m[:,:,12];features['see']=m[:,:,13]
    menus['tactics']=list(features)
    scores={'picker':-rank.astype(float),'history':m[:,:,1:4].sum(-1).astype(float),
            'hindsight':np.where(y,1./(cost+1),0.)}
    coeff={}
    train=valid&(~test[:,None])
    for name,keys in menus.items():
        x=np.stack([features[k] for k in keys],axis=-1).astype(float)
        b,w=fit(x[train],y[train].astype(float))
        coeff[name]={'intercept':b,**dict(zip(keys,w))}
        scores[name]=x@w+b
    save('models.json',coeff)
    metrics={}
    for name,z in scores.items():
        order=np.argsort(np.where(valid,-z,np.inf),axis=1,kind='stable')
        hits=np.take_along_axis(y,order,axis=1)
        take=np.cumsum(hits,axis=1)-hits==0
        work=take*np.take_along_axis(cost,order,axis=1)
        metrics[name]=np.column_stack((hits[:,0],np.minimum(256,work).sum(1),work.sum(1),order[:,0]!=0))
    def stats(sel):
        f,idx=np.unique(fam[sel],return_inverse=True)
        rng=np.random.default_rng(141218)
        reps=rng.multinomial(len(f),np.ones(len(f))/len(f),size=5000)
        n=reps@np.bincount(idx)
        out=dict(sets=sel.sum(),families=len(f),any=y[sel].any(1).mean(),unique=(y[sel].sum(1)==1).mean(),
                 uniform=(y[sel].sum(1)/p[sel,9]).mean(),methods={})
        for name,met in metrics.items():
            a=met[sel];base=metrics['picker'][sel]
            diff=a-base
            ci=np.percentile((reps@np.bincount(idx,weights=diff[:,0]))/n,[2.5,97.5])
            out['methods'][name]=dict(hit=a[:,0].mean(),gain=diff[:,0].mean(),ci=ci,changed=a[:,3].mean(),
                capped=a[:,1].sum(),work=a[:,2].sum(),saving=1-a[:,1:].sum(0)[:2]/base[:,1:].sum(0)[:2])
        return out
    return {k:stats(sel) for k,sel in [('development',~test),('holdout',test),('holdout12',test&(depth<=2)),('holdout35',test&(depth>2))]}
if __name__=='__main__':
    p,ids,rows=load()
    result=measure(p,ids)
    for name,sub in [('all',rows),('holdout',[r for r in rows if cases[r['i']]['test']])]:
        data={k:sum(r[k] for r in sub) for k in ['n','loops','eligible','samples']}
        data.update({k:sum(r['counts'][k] for r in sub) for k in rows[0]['counts']})
        result[name+'Census']=data
    save('summary.json',result)

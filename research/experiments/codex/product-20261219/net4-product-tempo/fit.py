"""Estimate the common output of the two perspectives and vary that component only."""
from pathlib import Path
import sys,time
R=Path(__file__).resolve().parent
D=R.parent
O=D/'net4-product-opportunity'
A=D/'net4-width512-adaptive'
sys.path.insert(0,str(O))
from scores import sha,read,np,chess,P,MODELS,Deployed,prep,feature,infer,inputs
def save(name,d):
    with (R/name).open('x',encoding='utf-8',newline='\n') as f:
        import json
        json.dump(d,f,allow_nan=False,indent=1)
def source():
    assert sha(O/'scores.py')=='609ba11d867e6082d1871c05f4b8b651e256cdd32dd0839c4af6ad94e2aea297'
    assert sha(A/'sha256.json')=='4226cd2ba1af8bad9c070a7a17147bf92228ea37da3971194adafcb8b3108020'
    assert sha(A/'predictions.json')==read(A/'sha256.json')['predictions.json']=='05b44f1826020f3da8639969e92834009ea65040feb01914788e51f69e3cf60b'
    return dict(prior=inputs(),sources={p.relative_to(D).as_posix():sha(p) for p in [O/'scores.py',A/'sha256.json',A/'predictions.json',R/'PLAN.md',R/'fit.py']})
qa2=255**2
# Compute exact quantized feature products and separate the king perspectives.
def prepare(z,rows):
    rows=list(rows)
    X=np.empty((len(rows),1025),np.int64)
    side=[];bucket=[];base=[];scale=[];half=[]
    for i,r in enumerate(rows):
        men,w,b,stm,h=prep(r['fen'])
        assert 7<=len(men)<=32
        side.append(stm);bucket.append((len(men)-2)//4)
        ph=min(sum((0,1,1,2,4,0)[m//64%6] for m in men),24)
        v=(ph*sum(z['mg'][men])+(24-ph)*sum(z['eg'][men]))//24
        base.append(int(v)*(1-2*stm))
        half.append(h)
        scale.append(208+sum((100,320,330,500,900,0)[m//64%6] for m in men)//120)
        for j,k in enumerate((w,b)):
            loc=(j^stm)*512
            f=feature(men,k,j)
            a=np.clip(z['w1'][f].sum(0,dtype=np.int32)+z['w1'][-1],0,255)
            X[i,loc:loc+512]=a[:512]*a[512:]
        X[i,1024]=qa2
    scale=np.array(scale,dtype=np.int64)
    half=np.array(half,dtype=np.int64)
    base=np.array(base,dtype=np.int64)
    bucket=np.array(bucket)
    head=z['w2'].reshape(8,1025).astype(np.int64)
    def run(mat):
        raw=(X*mat[bucket]).sum(1)
        cp=base+raw*400//(4096*qa2)
        scaled=cp*scale//256
        return (scaled-scaled*half//212).clip(-20000,20000)
    sym=common(head)
    orig=run(head)
    tempo=(X*sym[bucket]).sum(1)*400/(4096*qa2)
    mult=scale/256*(1-half/212)
    idx=np.array([r.get('i',i) for i,r in enumerate(rows)])
    return dict(run=run,orig=orig,tempo=tempo,mult=mult,idx=idx,rows=rows)
def common(head):
    return (head+head[:,np.r_[512:1024,0:512,1024]])*0.5
def adjust(head,coef):
    shift,bias=coef
    mask=common(head)
    v=head+shift*mask
    v[:,-1]+=bias*4096/400
    assert np.allclose(common(v)[:,:1024],(1+shift)*mask[:,:1024])
    assert np.allclose(v[:,:512]-v[:,512:1024],head[:,:512]-head[:,512:1024])
    assert abs(v).max()<32767
    return np.rint(v).astype(np.int64)
def learn(t,intercept=False):
    X=t['mult'][:,None]*np.column_stack([t['tempo'],np.ones(len(t['tempo']))])
    if intercept:X[:,0]=0
    y=np.array([r['120000'] for r in t['rows']])-t['orig']
    c=np.zeros(2)
    low=np.array([-1,-40])
    high=-low
    # Minimize convex Huber by exact constrained weighted quadratics under IRLS.
    for it in range(120):
        err=abs(X@c-y)
        w=50/np.maximum(err,50)
        M=X.T@(X*w[:,None])/len(X)+np.diag([25,.04])
        v=X.T@(w*y)/len(X)
        candidates=[np.linalg.solve(M,v).clip(low,high)]
        for j in (0,1):
            k=1-j
            for limit in (low[j],high[j]):
                zt=np.zeros(2);zt[j]=limit
                zt[k]=np.clip((v[k]-M[k,j]*limit)/M[k,k],low[k],high[k])
                candidates.append(zt)
        nc=min(candidates,key=lambda a:0.5*a@M@a-v@a)
        if np.max(np.abs(c-nc))<1e-8:
            c=nc
            break
        c=nc
    else:raise RuntimeError('fit did not converge')
    grad=X.T@np.clip(X@c-y,-50,50)/len(X)+np.array([25,.04])*c
    assert abs((c-grad).clip(low,high)-c).max()<1e-5
    return c
def identity(r):return tuple(r['fen'].split()[:2])
def run():
    start=time.process_time()
    s=source()
    engine=Deployed()
    parity=engine.verify()
    z=engine.z['product']
    head=z['w2'].reshape(8,1025)
    data=read(A/'predictions.json')
    a=prepare(z,data['A'])
    assert len(a['idx'])==1536 and len(set(a['idx']))==48
    fits={k:learn(a,k=='bias') for k in ('bias','tempo')}
    masks={k:adjust(head,c) for k,c in fits.items()}
    assert np.array_equal(adjust(head,[0,0]),head)
    assert all(int(engine.both(r['fen'])['product'])==s0 and engine.both(r['fen'])['old']==r['raw'] for s0,r in zip(a['orig'],a['rows'],strict=True))
    aset={identity(r) for r in data['A']}
    seen=sum(identity(r) in aset for r in data['B'])
    assert seen==0
    eligible=[r for r in data['B'] if chess.Board(r['fen']).occupied.bit_count()>=7]
    b=prepare(z,eligible)
    assert len(data['B'])==1084 and len(set(b['idx']))==72
    roots=read(P/'test.json')
    assert not any(identity(r) in aset for r in roots)
    t=prepare(z,roots)
    assert len(roots)==837
    for u in (b,t):
        for v,row in zip(u['orig'],u['rows'],strict=True):
            assert engine.both(row['fen'])['product']==v
            if u is b:assert engine.both(row['fen'])['old']==row['raw']
    for u in (a,b,t):
        u['pred']={'product':u['orig'],**{k:u['run'](w) for k,w in masks.items()}}
        for k,mask in masks.items():
            alt={**z,'w2':mask.ravel()}
            for i in range(0,len(u['rows']),37):
                assert u['pred'][k][i]==infer(alt,prep(u['rows'][i]['fen']))
    rng=np.random.default_rng(191219)
    def assess(u,cap,clip=False):
        raw=np.array([r[cap] for r in u['rows']])
        ids=np.ones(len(raw),dtype=bool) if clip or cap=='cp' else abs(raw)<=300
        y=raw[ids]
        preds={k:v[ids] for k,v in u['pred'].items()}
        if clip:y=y.clip(-500,500); preds={k:v.clip(-500,500) for k,v in preds.items()}
        ae={k:np.abs(v-y) for k,v in preds.items()}
        s=dict(n=len(y),mae={k:float(v.mean()) for k,v in ae.items()},
           mean_error={k:float((v-y).mean()) for k,v in preds.items()},
           mean_tempo=float(u['tempo'][ids].mean()),sd_tempo=float(u['tempo'][ids].std()))
        if u is b:
            beta=np.array([r['beta'] for r in u['rows']])[ids]
            threshold={k:((v>=beta)!=(y>=beta)).astype(int) for k,v in preds.items()}
            s['threshold']={k:float(v.mean()) for k,v in threshold.items()}
            keys,idx=np.unique(u['idx'][ids],return_inverse=True)
            n=len(keys)
            weights=rng.multinomial(n,np.full(n,1/n),size=20000)
            den=weights@np.bincount(idx)
            for field,z0 in [('gain',ae['product']-ae['tempo']),('over_intercept',ae['bias']-ae['tempo']),
                               ('threshold_gain',threshold['product']-threshold['tempo'])]:
                boot=(weights@np.bincount(idx,weights=z0))/den
                s[field]=[float(z0.mean()),*np.percentile(boot,[2.5,97.5]).tolist()]
        return s
    main=assess(b,'120000')
    lo=assess(b,'30000')
    clipped=assess(b,'120000',True)
    test=assess(t,'cp')
    gates=dict(effect=main['gain'][0]>=2,lower=main['gain'][1]>0,tempo=main['over_intercept'][0]>=1,
        lo=lo['gain'][0]>0,clipped=clipped['gain'][0]>0,threshold=main['threshold_gain'][0]>=0,
        root_retention=test['mae']['tempo']<=test['mae']['product']+.5)
    assert source()==s
    arr={k:h.astype(np.int16) for k,h in masks.items()}
    for key,u in [('train',a),('transfer',b),('protected',t)]:
        arr.update({key+'_'+k:v for k,v in u['pred'].items()})
        arr[key+'_idx']=u['idx'];arr[key+'_tempo']=u['tempo']
    with (R/'raw.npz').open('xb') as f:np.savez(f,**arr)
    out=dict(sources=s,versions=dict(numpy=np.__version__,chess=chess.__version__,python=sys.version),
        parity=parity,coefficients={k:dict(multiplier=float(v[0]+1),intercept=float(v[1])) for k,v in fits.items()},
        b_at_least_seven=len(eligible),shared_boards=seen,fit_diagnostic=assess(a,'120000'),primary=main,secondary=lo,
        clipped=clipped,protected=test,gate=gates,passed=all(gates.values()),raw=sha(R/'raw.npz'),cpu_seconds=time.process_time()-start)
    save('result.json',out)
    print(out['coefficients'],main,lo['gain'],clipped['gain'],test['mae'],gates,flush=True)
if __name__=='__main__':run()


"""Matched sample selection and held-out check. Run fit once before check."""
import os
os.environ.update(OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',MKL_NUM_THREADS='1')
import numpy as np,sys
from make import R,read,save,sha
from collect import stem,check,confirm

# All available at decision time. <= is the true branch. Child and parent scores use opposite perspectives.
cuts={
    'constant':[0], 'initial':[1,2,3,4,5], 'removed':[1,2,3,4], 'depth':[4,5,6,7],
    'order':[2,3,5,8,12,16], 'history':[-4000,-1000,-1,999,3999,7999,11999],
    'special':[0], 'cut':[0], 'improving':[0], 'noisy':[0], 'parenttt':[-1,0,2],
    'childtt':[-1,0,1,2], 'pieces':[8,14,20,26],
    'child':[-200,-100,-50,-20,-1,19,49,99,149,199,299],
    'uncertainty':[10,25,50,100,200], 'corrected':[-100,-50,-1,49,99,199],
    'swing':[-100,-50,-1,49,99,199], 'parent':[-200,-100,-50,-1,49,99,199],
    'best':[-200,-100,-50,-20,-5,-1]
}
tests=[(f,t) for f,l in cuts.items() for t in l]
def features(x):
    margin=x[:,14]+x[:,24]
    return dict(constant=np.zeros(len(x),dtype=int),initial=x[:,5]-x[:,6],removed=x[:,6],depth=x[:,4],
                order=x[:,7],history=x[:,8],special=x[:,9]>=88000000,cut=x[:,10],improving=x[:,11],
                noisy=x[:,12],parenttt=x[:,13],childtt=x[:,26],pieces=x[:,19],child=margin,
                uncertainty=abs(margin),corrected=x[:,14]+x[:,23],swing=x[:,15]+x[:,23],
                parent=x[:,16]-x[:,14],best=x[:,17]-x[:,14])
def inputs():
    confirm()
    out={p.name:sha(p) for p in [R/f for f in ('inputs.json','verified.json','policy.py','ANALYSIS.md','SCHEMA.md')]}
    # Include both panels' raw hashes. Do not load B predictions at fit.
    for f in sorted((R/'rows').glob('*')):out[f.relative_to(R).as_posix()]=sha(f)
    return out
def panel(g):
    groups=[]
    for r in read(R/'roots.json'):
        if r['group']!=g:continue
        f=stem(r)
        with np.load(f.with_suffix('.npz'),allow_pickle=False) as z:y=z['x']
        assert read(f.with_suffix('.json'))['sha']==sha(f.with_suffix('.npz'))
        check(np,y)
        ok=(y[:,31]==0)&(y[:,21]==1)&(y[:,37:62:6].sum(1)==0)
        x=y[ok]
        assert np.all(x[:,50]==1) and np.all(x[:,56]==1)
        can=np.column_stack((np.ones(len(x),dtype=bool),x[:,38]>0,x[:,44]>0))
        scores=x[:,[35,41,47]]
        work=x[:,[36,42,48]]
        pred=np.where(can,scores,scores[:,0,None])>x[:,14,None]
        cost=np.where(can,work,work[:,0,None])
        deep=x[:,[53,59]]>x[:,14,None]
        bad1=pred!=deep[:,0,None]
        bad2=pred!=deep[:,1,None]
        groups.append(dict(i=r['i'],nodes=r['nodes'],sample=len(y),x=x,can=can,pred=pred,cost=cost,
                           deep=deep,bad=np.stack((bad1&bad2,bad1,bad2),axis=2)))
    assert len(groups)==(48 if g=='A' else 72)
    return groups
def stats(d):
    """Return counts of applicable actions, changes in stable error and extra work for each pair of predicates."""
    mask=d['can'][:,1:].any(1)
    fields=features(d['x'][mask])
    yes=np.array([fields[f]<=t for f,t in tests],np.float64)
    wrong=d['bad'][mask,:,0].astype(np.int64)
    n=d['cost'][mask]
    values=np.column_stack([d['can'][mask,1:],wrong[:,1:]-wrong[:,0,None],n[:,1:]-n[:,0,None]])
    return np.stack([(yes*col)@yes.T for col in values.T],axis=-1)
def fit(g,idx):
    # Every count is integral and fits f64 exactly. Minimize over complete depth-two binary trees.
    mat=np.sum([g[i]['mat'] for i in idx],0)
    e=sum(int(g[i]['bad'][:,0,0].sum()) for i in idx)
    n=sum(g[i]['nodes'] for i in idx)
    assert e>0 and n>0
    def leaf(m):
        contrib=m[...,2:4]/e+m[...,4:]*16/n
        v=np.concatenate([np.zeros((*contrib.shape[:-1],1)),np.where(m[...,:2]>=256,contrib,np.inf)],axis=-1)
        return np.min(v,-1),np.argmin(v,-1)
    def sub(m):
        left,al=leaf(m)
        right,ar=leaf(m[:,:1]-m)
        total=left+right
        # Give exact ties to the simpler (constant-first) representation.
        split=np.argmin(total.round(13),axis=1)
        cost=total[np.arange(len(tests)),split]
        def node(j):
            k=int(split[j])
            a,b=int(al[j,k]),int(ar[j,k])
            return a if a==b or k==0 else [*tests[k],a,b]
        return cost,node
    a,l=sub(mat)
    b,r=sub(mat[:1]-mat)
    j=int(np.argmin((a+b).round(13)))
    tree=l(j) if j==0 or l(j)==r(j) else [*tests[j],l(j),r(j)]
    return tree,float(-(a[j]+b[j]))
def action(d,tree):
    fields=features(d['x'])
    def go(t):
        if isinstance(t,int):return t
        f,v,a,b=t
        return np.where(fields[f]<=v,go(a),go(b))
    want=np.broadcast_to(go(tree),(len(d['x']),))
    return np.where(d['can'][np.arange(len(want)),want],want,0)
def row(d,tree):
    n=len(d['x'])
    i=np.arange(n)
    choice=action(d,tree)
    err=d['bad'][i,choice]
    pred=d['pred'][i,choice]
    amt=int((d['cost'][i,choice]-d['cost'][:,0]).sum())
    wrong=d['bad'][:,0,0]
    return dict(i=d['i'],nodes=d['nodes'],sample=d['sample'],used=n,agree=int((d['deep'][:,0]==d['deep'][:,1]).sum()),
                fewer=int((choice==1).sum()),more=int((choice==2).sum()),local=int(d['cost'][:,0].sum()),delta=amt,
                base=int(wrong.sum()),policy=int(err[:,0].sum()),base1=int(d['bad'][:,0,1].sum()),policy1=int(err[:,1].sum()),
                base2=int(d['bad'][:,0,2].sum()),policy2=int(err[:,2].sum()),changed=int((pred!=d['pred'][:,0]).sum()),
                fixed=int((wrong&~err[:,0]).sum()),broke=int((~wrong&err[:,0]).sum()),
                missed=int((~pred&err[:,0]).sum()),old_missed=int((~d['pred'][:,0]&wrong).sum()))
def summary(rows,bootstrap=False):
    total={k:sum(t[k] for t in rows) for k in rows[0] if k!='i'}
    def metrics(t):
        work=t['delta']*16/t['nodes']
        ret={'work':work}
        for suf in ('','1','2'):
            gain=1-t['policy'+suf]/t['base'+suf]
            ret['gain'+suf]=gain
            ret['utility'+suf]=gain-work
        return ret
    d=dict(count=len(rows),total=total,metrics=metrics(total))
    if bootstrap:
        rng=np.random.default_rng(18122026)
        draw=rng.integers(len(rows),size=(20000,len(rows)))
        z=metrics({k:np.array([t[k] for t in rows])[draw].sum(1) for k in total})
        assert all(np.isfinite(v).all() for v in z.values())
        d['ci']={k:np.percentile(v,[2.5,97.5]).tolist() for k,v in z.items()}
    return d
def evaluate(g,tree,boot=False):
    rows=[row(d,tree) for d in g]
    return dict(**summary(rows,boot),rows=rows)
def development():
    lock=inputs()
    g=panel('A')
    for d in g:d['mat']=stats(d)
    records=[]
    trees=[]
    for fold in range(6):
        sel=[i for i in range(len(g)) if i%6!=fold]
        tree,_=fit(g,sel)
        trees.append(tree)
        records.extend(row(g[i],tree) for i in range(fold,len(g),6))
    cv=summary(records)
    tree,pred=fit(g,range(len(g)))
    fitted=evaluate(g,tree)
    assert abs(pred-fitted['metrics']['utility'])<1e-10
    assert len(records)==48 and inputs()==lock
    out=dict(lock=lock,tree=tree,training=fitted,folds=trees,cross=cv,records=records,
             reduce=evaluate(g,1),restore=evaluate(g,2),action=['identity','reduce one','restore one'])
    save(R/'fit.json',out)
    print('frozen',tree,'in sample',fitted['metrics'],'cross fit',cv['metrics'])
def held():
    dev=read(R/'fit.json')
    assert dev['lock']==inputs()
    g=panel('B')
    b=evaluate(g,dev['tree'],True)
    m=b['metrics']
    gate=dict(effect=m['utility']>=.03,interval=b['ci']['utility'][0]>0,cross=dev['cross']['metrics']['utility']>0,
              error=m['gain']>=-.01,work=m['work']<=.03,sensitivity=min(m['utility1'],m['utility2'])>=0)
    assert dev['lock']==inputs()
    save(R/'held.json',dict(fit=sha(R/'fit.json'),policy=b,reduce=evaluate(g,1),restore=evaluate(g,2),gate=gate,passed=all(gate.values())))
    print(b['total'],m,b['ci'],gate)
if __name__=='__main__':{'fit':development,'check':held}[sys.argv[1]]()

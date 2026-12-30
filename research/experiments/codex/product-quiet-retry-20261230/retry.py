"""A-only selection of a single extra quiet scout at failed parents. See PLAN.md."""
import os
for k in ('OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','OMP_NUM_THREADS'):
    os.environ[k]='1'
from collections import Counter
import hashlib, itertools, json, sys
from pathlib import Path
import numpy as np

R=Path(__file__).resolve().parent
SRC=R.parent/'product-quiet-access-20261221'
if not SRC.exists():
    SRC=R.parent/'sage-public-research/research/experiments/codex/product-quiet-access-20261221'
BLOBS={"all.json":"2b4d3cb033f47343add669bf9cd61b871e89d323","roots.json":"cc48bf81d5e92b12a8d42611e59ab1238ca907a3","inputs.json":"6c76e3a9c3e04ed2ca8746002c07f1a8a9212514"}
MANIFEST='233577c61a3fa9448cb4fd8a88544da3a92539c5f0a447d099f06af94eb1b48e'

def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def blob(name):
    b=(SRC/name).read_bytes()
    assert hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()==BLOBS[name]
    return json.loads(b)

def save(name,data):
    b=(json.dumps(data,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
    p=R/name
    if p.exists():assert p.read_bytes()==b, name
    else:
        with p.open('xb') as f:f.write(b)

def extract(slot,x):
    start=np.flatnonzero(np.r_[True,np.diff(x[:,39])!=0])
    sizes=np.diff(np.r_[start,len(x)])
    group=np.repeat(np.arange(len(start)),sizes)
    def some(v):return np.logical_or.reduceat(v,start)
    done=(x[start,36]==1)&~some((x[:,28]<0)|(x[:,30]<0))
    fail=x[start,35]<=x[start,7]
    f=x[:,27]>x[:,7]
    d=x[:,29]>x[:,7]
    stable=f&d
    tried=x[:,31]==2
    reduced=tried&(x[:,34]>0)&(x[:,32]<=x[:,7])
    one=reduced&(x[:,33]==1)
    assert np.all((x[:,3]>=3)&(x[:,3]<=6)&(np.abs(x[:,7])<=600))
    assert np.all(x[one,19]!=x[one,11])
    assert not np.any(tried&(x[:,32]>x[:,7])&fail[group]&done[group])
    out={}
    for label,m in [('all',done),('many',done&(sizes>=2))]:
        lo=m&fail
        out[label]=dict(menus=int(m.sum()),failed=int(lo.sum()),**{
            k:int((lo&some(v)).sum()) for k,v in dict(
                tried_stable=tried&stable,pruned_stable=(x[:,31]==1)&stable,
                reduced_stable=reduced&stable,one_stable=one&stable,
                one_fragile=one&f&~d,one_deep_only=one&d&~f,one_any=one).items()})
    # Repeat one-node failures immediately, at most through the first full-depth success.
    n=len(x)
    idx=np.arange(n)
    first=np.minimum.reduceat(np.where(one&f,idx,n),start)
    ran=one&done[group]&(idx<=first[group])
    hit=ran&f
    subsequent=tried&done[group]&(idx>first[group])
    assert int(hit.sum())==int((done&(first<n)).sum())
    out['immediate']=dict(attempts=int(ran.sum()),passed=int(hit.sum()),
        stable_gained=int((hit&fail[group]&d).sum()),fragile_gained=int((hit&fail[group]&~d).sum()),
        stable_replaced=int((hit&~fail[group]&d).sum()),fragile_replaced=int((hit&~fail[group]&~d).sum()),
        extra=int(x[ran,28].sum()),avoided_quiet=int(x[subsequent,33].sum()))
    # Compact table in ordinary move order. Last three fields are labels only.
    take=one&done[group]&fail[group]
    y=x[take]
    table=np.column_stack((np.full(len(y),slot),y[:,39],y[:,3],y[:,9],
        y[:,7]-y[:,6],y[:,7]-y[:,32],y[:,22],f[take],d[take],y[:,28]))
    return out,table

def load(split):
    cases=blob('roots.json')
    records=blob('all.json')
    assert sha(SRC/'inputs.json')==MANIFEST==records['manifest']
    blob('inputs.json')
    rows={}
    tables=[]
    for i,(t,r) in enumerate(zip(cases,records['logs'],strict=True)):
        assert i==r['slot']==t['slot'] and t['group']==r['group']==('A' if i<240 else 'B')
        if t['group']!=split:continue
        assert r['nodes']==163840 and r['at_cap']==0
        p=SRC/'rows'/('%s%03d.npz'%(split,i))
        assert sha(p)==r['sha'],i
        with np.load(p,allow_pickle=False) as ar:x=ar['x']
        assert x.dtype==np.int64 and x.shape==(r['actions'],40)
        if len(x):
            rows[i],tbl=extract(i,x)
            assert rows[i]['all']['menus']==r['complete']
            tables.append(tbl)
        else:
            assert r['nonempty']==0
            rows[i]={}
    assert len(rows)==(240 if split=='A' else 120)
    totals={}
    for key in ('all','many','immediate'):
        c=Counter()
        for v in rows.values():c.update(v.get(key,{}))
        totals[key]=dict(c)
    if split=='A':
        m=totals['many']
        assert (m['menus'],m['tried_stable'],m['pruned_stable'])==(43635,1338,1594)
    tot_nodes=163840*len(rows)
    imm=totals['immediate']
    imm['projected_fraction']=32*(imm['extra']-imm['avoided_quiet'])/tot_nodes
    return rows,np.concatenate(tables),totals,tot_nodes

def grid():
    for order,h,g,s,m,c in itertools.product(('first','closest'),(False,True),
            (16,48,96,192,None),(0,75,None),(3,4,6),(None,0,1)):
        yield dict(order=order,nonnegative=h,gap=g,static=s,depth=m,cut=c)

def choose(t,rule):
    if rule is None:return t[:0]
    keep=t[:,2]<=rule['depth']
    if rule['nonnegative']:keep&=t[:,6]>=0
    if rule['gap'] is not None:keep&=t[:,5]<=rule['gap']
    if rule['static'] is not None:keep&=t[:,4]<=rule['static']
    if rule['cut'] is not None:keep&=t[:,3]==rule['cut']
    cand=t[keep]
    if len(cand)==0:return cand
    first=np.flatnonzero(np.r_[True,np.any(cand[1:,:2]!=cand[:-1,:2],axis=1)])
    if rule['order']=='first':return cand[first]
    gap=cand[:,5]
    best=np.repeat(np.minimum.reduceat(gap,first),np.diff(np.r_[first,len(gap)]))
    take=np.minimum.reduceat(np.where(gap==best,np.arange(len(gap)),len(gap)),first)
    return cand[take]

def count(t):
    full=t[:,7]==1
    deep=t[:,8]==1
    a=int((full&deep).sum())
    b=int((full&~deep).sum())
    return dict(attempts=len(t),stable=a,fragile=b,deep_only=int((~full&deep).sum()),
                net=a-2*b,cost=int(t[:,9].sum()))

def fit(t,nodes):
    best=None
    rank=(0,0)
    options=[]
    for rule in grid():
        v=count(choose(t,rule))
        ok=100*32*v['cost']<=2*nodes
        new=(v['net'],-v['cost'])
        if ok and new>rank:
            rank,best=new,rule
        options.append(dict(rule=rule,affordable=ok,**v))
    save('grid.json',options)
    return best

def run(split):
    a=split=='A'
    files={p:sha(R/p) for p in ('PLAN.md','retry.py')}
    if not a:
        model=json.loads((R/'fit.json').read_bytes())
        assert model['scripts']==files and model['grid']==sha(R/'grid.json')
        rule=model['rule']
    rows,t,summary,nodes=load(split)
    if a:rule=fit(t,nodes)
    picked=choose(t,rule)
    result=count(picked)
    for slot in rows:
        rows[slot]['picked']=count(picked[picked[:,0]==slot])
    matrix=np.array([[v['picked'][k] for k in result] for v in rows.values()],np.int64)
    assert matrix.sum(0).tolist()==list(result.values())
    n=len(rows)
    rng=np.random.default_rng(30122632)
    draws=rng.multinomial(n,np.full(n,1/n),20000)@matrix
    ci={k:np.quantile(draws[:,i],[.025,.975]).tolist() for i,k in enumerate(result)}
    active={k:int((matrix[:,i]>0).sum()) for i,k in enumerate(result)}
    v=dict(scripts=files,grid=sha(R/'grid.json'),observed=summary,rule=rule,counts=result,
        root_interval=ci,positive_slots=active,net_per_million=result['net']*32*1000000/nodes,
        projected_fraction=result['cost']*32/nodes)
    if not a:
        v['selection']=sha(R/'fit.json')
        v['priority']=result['net']>=30 and ci['net'][0]>0 and v['projected_fraction']<=.03
    save('fit.json' if a else 'check.json',dict(slots=rows,**v))
    print(json.dumps(v,sort_keys=True))

if __name__=='__main__':
    assert __debug__ and len(sys.argv)==2
    run({'fit':'A','check':'B'}[sys.argv[1]])

"""Calibrate one policy coefficient and history terms on previously labelled Sage states."""
from pathlib import Path
import math,sys,os,json,hashlib
for v in ('OMP_NUM_THREADS','MKL_NUM_THREADS','OPENBLAS_NUM_THREADS','NUMBA_NUM_THREADS'):
    os.environ[v]='1'
R=Path(__file__).resolve().parent
F=R.parent/'net4-product-policy-fit'
P=R.parent/'net4-product-quiet-policy'
sys.path[:0]=[str(R),str(P)]
from menus import menu,roots,features,sha,read,store,np,numba,env
from policy_core import context,score,combine,history_value,SCALE,Q

RIDGE=4.
SIZE=253
WEIGHTS=F/'run/policy-2.npz'
assert sha(WEIGHTS)==read(F/'run/result.json')['evaluations'][-1]['model']
NAMES='embedding offset proj square delta contact'.split()
with np.load(WEIGHTS,allow_pickle=False) as ar:
    NET={k:ar[k] for k in NAMES}
assert sha(R/'geometry.py')==read(R.parent/'net4-product-policy-data/build.json')['sources']['geometry.py']
assert sha(P/'coefficients.json')=='37b5668fba92841b73ea5b1eb24b961d85fd303e9ee82eddfdb9d7023bedbf90'
HAND=np.asarray(read(P/'coefficients.json')['coefficients'],np.int32)

@numba.njit(cache=True)
def predict(x,embedding,offset,proj,square,delta,contact):
    bd=np.full(120,-1,np.int8)
    a=np.empty(240,np.int16)
    h=np.empty(192,np.int32)
    raw=np.empty(len(x),np.int32)
    for i in range(len(x)):
        v=x[i]
        side=v[4]
        if i==0 or v[39]!=x[i-1,39]:
            for sq in range(64):
                bd[21+sq%8+10*(sq//8)]=(v[14+sq//16]>>(4*(sq%16)))&15
            h=context(bd,a,side,embedding,offset)
        raw[i]=score(bd,a,side,v[19],h,proj,square,delta,contact)
    return raw

def corpus():
    xs,ys,ps,ns=[],[],[],[]
    for slot,x in roots('A'):
        if not len(x):continue
        f=features(x)
        first,size,valid,yes,no=menu(x)
        mixed=valid & np.logical_or.reduceat(yes,first) & np.logical_or.reduceat(no,first)
        viable=yes|no
        use=np.repeat(mixed,size)&viable
        xs.append(f[use,:6])
        ps.append(predict(x,*NET.values())[use])
        ys.append(yes[use])
        ns.append(np.add.reduceat(viable.astype(np.int64),first)[mixed])
    x,y,p,n=map(np.concatenate,(xs,ys,ps,ns))
    starts=np.r_[0,n.cumsum()]
    assert len(x)==starts[-1]==408666 and len(n)==15654
    counts=np.add.reduceat(y.astype(np.int64),starts[:-1])
    target=y/np.repeat(counts,n)
    diag=np.full(SIZE,RIDGE)
    for j in range(6):
        diag+=np.bincount(x[:,j],weights=np.repeat(1/n,n),minlength=SIZE)
    prior=p/Q
    prior-=np.repeat(np.add.reduceat(prior,starts[:-1])/n,n)
    return x,target,starts,prior,diag

@numba.njit(cache=True)
def lossgrad(w, x, target, starts, prior):
    g = w*RIDGE
    obj = RIDGE*0.5*(w*w).sum()
    z = np.empty(len(x))
    for group in range(len(starts)-1):
        a,b = starts[group],starts[group+1]
        maximum = -1e100
        for i in range(a,b):
            v = w[-1]*prior[i]
            for j in range(x.shape[1]):
                v += w[x[i,j]]
            maximum = max(v,maximum)
            obj -= v*target[i]
            z[i] = v
        den = 0.0
        for i in range(a,b):
            z[i] = math.exp(z[i]-maximum)
            den += z[i]
        obj += maximum + math.log(den)
        for i in range(a,b):
            diff = z[i]/den - target[i]
            g[-1] += diff*prior[i]
            for j in range(x.shape[1]):
                g[x[i,j]] += diff
    return obj, g


def solve(fun):
    w = np.zeros(SIZE)
    v, g = fun(w)
    log, hist = [], []
    for it in range(81):
        gn = float(np.linalg.norm(g))
        log.append(dict(step=it,loss=v,norm=gn))
        if gn < 1e-4 or it == 80:
            break
        d = -g
        alphas = []
        for s,y,rho in reversed(hist):
            a = rho*(s@d)
            alphas.append(a)
            d -= y*a
        if hist:
            s,y,rho = hist[-1]
            d /= rho*(y@y)
        for (s,y,rho),a in zip(hist,reversed(alphas),strict=True):
            d += s*(a-rho*(y@d))
        slope = d@g
        assert slope < 0
        step = 1.
        while True:
            wt = w+step*d
            vt, gt = fun(wt)
            if vt <= v+1e-4*slope*step:
                break
            step *= .5
            assert step > 2**-32
        s, y = wt-w, gt-g
        if s@y > 1e-15:
            hist.append((s,y,1./(s@y)))
            hist = hist[-12:]
        w, v, g = wt, vt, gt
    return w, log


def fit(x,target,starts,prior,diag):
    diag=diag.copy()
    diag[-1]+=np.sum(np.add.reduceat(prior**2,starts[:-1])/np.diff(starts))
    pre=1/np.sqrt(diag)
    def fun(t):
        v,g=lossgrad(pre*t,x,target,starts,prior)
        return v,g*pre
    rng=np.random.default_rng(29122672)
    v=rng.standard_normal(SIZE)
    s=rng.standard_normal(SIZE)/math.sqrt(SIZE)
    numeric=(fun(v+s*.001)[0]-fun(v-s*.001)[0])/.002
    exact=fun(v)[1]@s
    assert abs(numeric-exact)<.0002,(numeric,exact)
    sol,log=solve(fun)
    q=np.rint(sol*pre*SCALE)
    assert np.abs(q).max()<32768
    obj=lossgrad(q/SCALE,x,target,starts,prior)[0]
    assert obj<log[0]['loss'] and obj<log[-1]['loss']+.2
    return dict(steps=log,export=obj,gradient=[numeric,exact],coef=q.astype(np.int16).tolist())

@numba.njit(cache=True)
def apply(x,start,size,raw,w):
    out=np.empty(len(x),np.int32)
    history=np.empty(len(x),np.int32)
    for i in range(len(x)):
        s=x[i,22]
        flag=1 if s==90000000 else 2 if s==89000000 else 3 if s==88000000 else 0
        history[i]=history_value(w,flag,x[i,23],x[i,24],x[i,25])
    for j in range(len(start)):
        pos=start[j]
        combine(history[pos:],raw[pos:],size[j],int(w[-1]),out[pos:])
    for i in range(len(x)):out[i]+=int(x[i,22]>=88000000)
    return out,history

def diagnose(x,b,w):
    f=features(x)
    start,size,valid,yes,no=menu(x)
    raw=predict(x,*NET.values())
    new,history=apply(x,start,size,raw,w)
    assert np.array_equal(history,w[f[:,:6]].sum(1))
    greater=(x[:,22]>=88000000).astype(int)
    z=history.astype('f8')/SCALE
    c=z+np.floor(raw.astype('f8')*w[-1]/Q+.5)/SCALE
    exp=lambda v:np.repeat(np.log(np.add.reduceat(np.exp(v),start)),size)
    diff=(c-exp(c))-(z-exp(z))
    move=(diff>=math.log(3)).astype(int)-(diff<=-math.log(3)).astype(int)
    assert np.array_equal(new,np.rint(c*(8*SCALE)).astype(int)+2*(move+1)+greater)
    scores=dict(t13=x[:,22],historical=b[f[:,:6]].sum(1),local=HAND[f].sum(1),policy=raw,combined=new)
    avail=np.logical_or.reduceat(yes,start)
    masks=dict(all=valid,deep=valid&(x[start,3]>=4),far=valid&(x[start,3]>=5),
               middle=valid&(x[start,10]>=13)&(x[start,10]<=28))
    out={k:dict(n=int(v.sum()),available=int((avail&v).sum())) for k,v in masks.items()}
    for key,v in scores.items():
        order=np.lexsort((-v.astype(np.int64),x[:,39]))
        assert np.array_equal(x[order,39],x[:,39])
        rank=np.arange(len(x))-np.repeat(start,size)
        first=yes[order[start]]
        three=np.logical_or.reduceat(yes[order]&(rank<3),start)
        for k,m in masks.items():
            out[k][key]=[int((first&m).sum()),int((three&m).sum())]
    for k,m in masks.items():
        use=np.repeat(m,size)
        out[k]['signals']=[[int((use&(move==a)&tag).sum()) for tag in [yes,no,~(yes|no)]] for a in [-1,0,1]]
    return out

def main():
    job=sys.argv[1:]
    code={n:sha(R/n) for n in ['calibrate.py','geometry.py','policy_core.py','zpolicy.py','insert.py','PLAN.md']}
    code.update(model=sha(WEIGHTS),input=sha(P/'menus.py'),old=sha(P/'quiet.py'),frozen=sha(P/'coefficients.json'))
    if job==['fit']:
        x,y,s,p,d=corpus()
        base=fit(x,y,s,np.zeros_like(p),d)
        model=fit(x,y,s,p,d)
        record=dict(code=code,environment=env(),control=base,model=model,groups=len(s)-1,targets=len(x))
        store(R/'blend.json',record)
        print(base['export'],model['export'],model['coef'][-1]/SCALE,flush=True)
        assert 0<model['coef'][-1]<=4*SCALE
        np.savez(R/'policy.npz',**NET,blend=np.asarray(model['coef'],np.int16))
    else:
        assert job==['check']
        rec=read(R/'blend.json')
        assert rec['code']==code
        b=np.array(rec['control']['coef'],np.int16)
        w=np.array(rec['model']['coef'],np.int16)
        with np.load(R/'policy.npz') as ar:
            for k,v in dict(**NET,blend=w).items():assert np.array_equal(ar[k],v)
        data={str(slot):diagnose(x,b,w) for slot,x in roots('B') if len(x)}
        totals={}
        for k in next(iter(data.values())):
            totals[k]={f:np.sum([r[k][f] for r in data.values()],axis=0).tolist() for f in next(iter(data.values()))[k]}
        assert totals['all']['available']==8123 and totals['all']['t13'][0]==4267
        assert totals['all']['local'][0]==5009
        store(R/'check.json',dict(inputs=sha(R/'blend.json'),model=sha(R/'policy.npz'),raw=data,summary=totals))
        print(totals['deep'],flush=True)
if __name__=='__main__':main()

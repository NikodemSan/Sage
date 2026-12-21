"""Offline, non-shipping test of contact geometry on competing quiet moves."""
from pathlib import Path
import os,sys,hashlib,json,time,platform
for k in ('OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMBA_NUM_THREADS','OMP_NUM_THREADS'):
    os.environ[k]='1'
import numpy as np, numba, chess, scipy
from scipy.sparse import csr_matrix
from scipy.sparse.linalg import LinearOperator, cg
from collections import Counter
from ctypes import Structure,windll,byref,sizeof,c_size_t,c_ulong,c_void_p
R=Path(__file__).resolve().parent
D=R.parent
Q=D/'net4-product-review14'
def digest(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
assert __debug__ and digest(Q/'quality.py')=='5c3c3a7ff84c60565a1c4316e2728c522953b49a11a74184a62ff23ce28efc93'
sys.path.insert(0,str(Q))
import quality as q
read=q.read
hold=q.hold
counts=1+768+2*6144
edges=counts+144
length=edges+768*768
arms={'placement':counts,'counts':edges,'geometry':length}
def write(p,obj):
    with p.open('x',encoding='utf8',newline='\n') as w:json.dump(obj,w,indent=1,sort_keys=True,allow_nan=False)
def peak_mib():
    class PMC(Structure):
        _fields_=[('cb',c_ulong),('faults',c_ulong)]+[(n,c_size_t) for n in 'abcdefgh']
    z=PMC()
    z.cb=sizeof(z)
    assert windll.psapi.GetProcessMemoryInfo(c_void_p(-1),byref(z),z.cb)
    return round(z.a/1048576,1)

def geometry():
    targets=np.full((768,8,7),-1,np.int16)
    orth=[(-1,0),(1,0),(0,1),(0,-1)]
    diag=[(a,b) for a in (-1,1) for b in (-1,1)]
    knight=[(a,b) for a in (-2,-1,1,2) for b in (-2,-1,1,2) if abs(a)+abs(b)==3]
    for p in range(768):
        role=p//64%6
        r,f=divmod(p%64,8)
        pawn=[(1 if p<384 else -1,k) for k in (-1,1)]
        steps=(pawn,knight,diag,orth,orth+diag,orth+diag)[role]
        for j,(dr,df) in enumerate(steps):
            for k in range(1,8 if role in (2,3,4) else 2):
                a=r+dr*k;b=f+df*k
                if not (0<=a<8 and 0<=b<8):break
                targets[p,j,k-1]=8*a+b
    return targets
rays=geometry()
@numba.njit(inline='always')
def push(fid,sgn,seen,score,ix,n,stamp):
    if seen[fid]!=stamp:
        ix[n]=fid
        n+=1
        seen[fid]=stamp
        score[fid]=sgn
    else:score[fid]+=sgn
    return n
@numba.njit
def sparse(rows,ray):
    nrows=len(rows)//2
    # At most 32 men x (3 placement + 8 * 2 contacts) x two children.
    ix=np.empty(1216,np.int32)
    seen=np.full(length,-1,np.int32);score=np.empty(length,np.int16)
    board=np.empty(64,np.int32);codes=np.empty(32,np.int32)
    ind=np.empty(1217*nrows,np.int32)
    weights=np.empty(1217*nrows,np.int16)
    ptr=np.zeros(nrows+1,np.int32)
    metrics=np.zeros(4,np.int64)
    st=0
    for t in range(nrows):
        n=0
        assert rows[2*t,35]==rows[2*t+1,35]
        for j in range(2):
            r=rows[2*t+j];sgn=2*j-1
            board[:]=-1
            stm=r[35]
            nman=0;k0=-1;k1=-1
            for a in range(32):
                p=int(r[a])
                if p==768:break
                assert p>=0 and p<768
                if stm:p=((p+384)%768)^56
                assert board[p%64]<0
                board[p%64]=p;codes[a]=p
                if p//64==5:k0=p%64
                if p//64==11:k1=(p%64)^56
                nman+=1
            assert k0>=0 and k1>=0
            u=(2*(k0//16)+(k0%8)//4)*768+769
            v=(2*(k1//16)+(k1%8)//4)*768+769+6144
            contacts=0
            for a in range(nman):
                p=codes[a]
                n=push(1+p,sgn,seen,score,ix,n,t)
                n=push(u+p,sgn,seen,score,ix,n,t)
                n=push(v+(((p+384)%768)^56),sgn,seen,score,ix,n,t)
                for d in range(8):
                    for h in range(7):
                        s=ray[p,d,h]
                        if s<0:break
                        target=board[s]
                        if target<0:continue
                        x=counts+(p//64)*12+target//64
                        y=edges+768*p+target
                        n=push(x,sgn,seen,score,ix,n,t)
                        n=push(y,sgn,seen,score,ix,n,t)
                        contacts+=1
                        break
            metrics[0]+=1
            metrics[1]+=contacts
        ind[st]=0;weights[st]=0;st+=1
        for i in range(n):
            k=ix[i]
            if score[k]:
                ind[st]=k;weights[st]=score[k];st+=1
                if k>=edges:metrics[2]+=1
                elif k>=counts:metrics[3]+=1
        ptr[t+1]=st
    return ind[:st].copy(),weights[:st].copy(),ptr,metrics
def boardkeys(child):
    b=chess.Board(None)
    for p in child[:32].tolist():
        if p==768:break
        b.set_piece_at(p%64,chess.Piece(p//64%6+1,p<384))
    b.turn=child[35]==0
    assert b.king(True)==(child[34]&255) and b.king(False)==(child[34]>>8)
    if b.turn==chess.BLACK:b=b.mirror()
    slot=lambda x:(chess.square_rank(x)//2)*2+(chess.square_file(x)//4)
    def ident(m,s):
        return 64*(m.piece_type-1+(0 if m.color else 6))+s
    cs=Counter()
    for s,m in b.piece_map().items():
        p=ident(m,s)
        cs[1+p]+=1
        for dst in b.attacks(s):
            tgt=b.piece_at(dst)
            if tgt:
                k=ident(tgt,dst)
                cs[counts+(p//64)*12+k//64]+=1
                cs[edges+768*p+k]+=1
    for j,pos in enumerate((b,b.mirror())):
        u=769+6144*j+768*slot(pos.king(True))
        for s,m in pos.piece_map().items():cs[u+ident(m,s)]+=1
    return cs
def check(rows):
    ids,values,starts,m=sparse(rows,rays)
    for k,v in enumerate(starts[:-1]):
        x=boardkeys(rows[2*k+1])
        x.subtract(boardkeys(rows[2*k]))
        expected={i:z for i,z in x.items() if z}
        e=starts[k+1];a=ids[v+1:e]
        assert ids[v]==0 and len(a)==len(expected)
        assert dict(zip(a,values[v+1:e]))==expected
    # Reverse all pairs to check sign, including the king-dependent difference.
    ia,va,sa,ma=sparse(np.ascontiguousarray(rows.reshape(-1,2,36)[:,::-1,:]).reshape(-1,36),rays)
    assert np.array_equal(starts,sa) and np.array_equal(m,ma)
    for k,v in enumerate(starts[:-1]):
        e=starts[k+1]
        assert dict(zip(ids[v:e],values[v:e]))==dict(zip(ia[v:e],-va[v:e]))
    return dict(pairs=len(rows)//2,contacts=int(m[1]),geometry_diff=int(m[2]))
def source():
    hold(Path(__file__))
    hold(R/'PLAN.md')
    hold(R/'NUMERICS.md')
    hold(Q/'quality.py')
    rows,z,pc=q.inputs()
    m=read(q.S/'manifest.json')['arrays']['train']
    tr=np.load(hold(q.S/m['path'],m['sha256']),mmap_mode='r')
    src=np.load(hold(q.S/m['source']['path'],m['source']['sha256']),mmap_mode='r')
    assert tr.shape==(1535606,2,36) and tr.dtype==np.int16 and tr.flags['C_CONTIGUOUS']
    assert set(src[:,0]).isdisjoint(set(z['holdout_frame']))
    assert len(np.unique(src[:,0]))==240
    assert np.array_equal(tr[:,:,35][:,0],tr[:,:,35][:,1])
    V=D/'net4-product1024/fast/run-4'
    rep=hold(V/'verified.json','283e5fecc342e3b465b7de7ab5ca7f031bcfb5d19b3670d65acfb6655e06e242')
    parent=hold(V/'epoch-4.npz','b79b436f52db150db3ebed71172d80c88e9c16dee2babf6f78708534df212bd2')
    raw=q.assess('product',rep,'product1024',1,parent,rows)
    assert np.array_equal(raw,np.r_[z['parent_test'],z['parent_teacher'],z['parent_holdout']])
    return tr.reshape(-1,36),rows[837:],raw[837:],z,pc,parent
def gap(v):
    return v[1::2].astype(np.float64)-v[::2]
def get_parent(net,rows):
    z=dict(np.load(net,allow_pickle=False))
    return q.compute(rows,z['w1'],z['w2'].reshape(8,-1).astype(np.int64),z['mg'],z['eg'],
                     np.array([0,1,1,2,4,0]*2),np.array([100,320,330,500,900,0]*2),1)
def design(rows,prior):
    ptr=np.empty(len(rows)//2+1,np.int32);ptr[0]=0
    cols=[];vals=[];metrics=np.zeros(4,np.int64)
    for j in range(0,len(rows)//2,4096):
        a,b,pi,m=sparse(rows[2*j:2*(j+4096)],rays)
        ptr[j+1:j+len(pi)]=pi[1:]+ptr[j]
        cols.append(a);vals.append(b)
        metrics+=m
    ids=np.concatenate(cols);del cols
    val=np.concatenate(vals).astype(np.float64);del vals
    assert ptr[-1]==len(ids)==len(val)
    assert np.all(ids[ptr[:-1]]==0) and ids.min()==0 and ids.max()<length
    val[ptr[:-1]]=prior/128.
    matrix=csr_matrix((val,ids,ptr),shape=(len(prior),length))
    return matrix,dict(rows=int(metrics[0]),edges=int(metrics[1]),changed=int(metrics[2]),countChanges=int(metrics[3]),nnz=int(ptr[-1]))
@numba.njit
def diagonal(ids,vals,n):
    a=np.zeros(n,np.float64)
    for i in range(len(ids)):a[ids[i]]+=vals[i]*vals[i]
    return a
def solve(X,y):
    n=X.shape[1]
    z=diagonal(X.indices,X.data,n)
    inv=1/(z+128.)
    def apply(w):
        return X.T@(X@w)+128.*w
    A=LinearOperator((n,n),matvec=apply,dtype=np.float64)
    M=LinearOperator((n,n),matvec=lambda w:w*inv,dtype=np.float64)
    b=X.T@y
    ticks=[]
    w,info=cg(A,b,rtol=1e-6,atol=0.,maxiter=1280,M=M,callback=lambda w:ticks.append(1))
    res=np.linalg.norm(apply(w)-b)/np.linalg.norm(b)
    r=dict(steps=len(ticks),info=int(info),residual=float(res),active=int((z>0).sum()),
           cols=n,l2=float(w@w),train_rmse=float(np.sqrt(np.mean(np.square(y-X@w)))))
    print('solve',r,flush=True)
    assert r['info']==0 and res<2e-6 and np.isfinite(w).all()
    return w,r
def compare(pred,t,fr,pc):
    t=t.clip(-300,300)
    keys,ix=np.unique(fr,return_inverse=True)
    assert len(t)==len(pc)==len(ix) and len(keys)==16
    sample=np.random.default_rng(20122604).multinomial(16,np.ones(16)/16,20000)
    answer={}
    for name,mask in [('all',pc>0),('7-20',pc<=20),('21-28',(pc>=21)&(pc<=28)),('29-32',pc>=29)]:
        out={}
        frameN=np.bincount(ix[mask],minlength=16)
        assert frameN.min()>0
        losses={}
        for k,v in pred.items():
            loss=(.5-.5*np.sign(t*v))*abs(t)
            row=dict(n=int(mask.sum()),cost=float(loss[mask].mean()),mae=float(abs(t-v)[mask].mean()),gain={})
            for name0,base in losses.items():
                g=base-loss
                perframe=np.bincount(ix[mask],weights=g[mask],minlength=16)
                ci=np.quantile((sample@perframe)/(sample@frameN),[.025,.975])
                row['gain'][name0]=dict(mean=float(g[mask].mean()),ci=ci.tolist(),
                    changed=int(((np.sign(v)!=np.sign(pred[name0]))&mask).sum()),better=int(((g>0)&mask).sum()),
                    worse=int(((g<0)&mask).sum()),positive=int((perframe>0).sum()),frames=perframe.tolist())
            losses[k]=loss
            out[k]=row
        answer[name]=out
    return answer
def run(action):
    assert action in ('fit','check')
    start=time.time();t0=time.process_time()
    tr,ev,p,z,pc,net=source()
    witness={}
    for tag,b,step in [('train',tr,3027),('grade',ev[:3072],7),('archive',ev[3072:],301)]:
        witness[tag]=check(np.ascontiguousarray(b.reshape(-1,2,36)[::step]).reshape(-1,36))
    d=dict(inputs=q.pins,checks=witness,oracle=len(p)+837,
           environment=dict(python=sys.version,numpy=np.__version__,scipy=scipy.__version__,chess=chess.__version__,numba=numba.__version__,os=platform.system()))
    test=R/'long-check.json'
    if action=='check':
        y0=gap(p[:4096])
        sub,_=design(ev[:4096],y0)
        coef,info=solve(sub,np.sin(y0))
        assert np.isfinite(coef).all()
        print(witness,len(p)+837,peak_mib(),flush=True)
        write(test,d)
        print(digest(test))
        return
    assert read(test)==d
    hold(test)
    train=get_parent(net,tr)
    base=gap(train)
    target=gap(tr[:,32]).clip(-300,300)-base
    x,d['train']=design(tr,base)
    held,d['test']=design(ev,gap(p))
    print(d['train'],d['test'],peak_mib(),flush=True)
    pred={'parent':gap(p)};coefs={};d['solver']={}
    for arm,n in arms.items():
        part=x if n==length else x[:,:n]
        w,d['solver'][arm]=solve(part,target)
        del part
        coefs[arm]=w
        pred[arm]=pred['parent']+held[:,:n]@w
    d['analysis']=out={}
    for key,k,span,f in [('archive','archive',slice(1536,None),'holdout_frame'),
              ('500k','sf18_hi',slice(0,1536),'sf18_frame'),('120k','sf18_lo',slice(0,1536),'sf18_frame')]:
        out[key]=compare({arm:v[span] for arm,v in pred.items()},gap(z[k]),z[f],pc[span])
        print(key,[(k,round(row['cost'],4)) for k,row in out[key]['all'].items()],flush=True)
    go=out['archive']['all']['geometry']['gain']
    d['criteria']=dict(placement=go['placement']['mean']>=.23 and go['placement']['ci'][0]>0,
         counts=go['counts']['mean']>=.10 and go['counts']['ci'][0]>0,parent=go['parent']['mean']>0,
         crowded=out['archive']['21-28']['geometry']['gain']['placement']['mean']>0,
         regrade=out['500k']['all']['geometry']['gain']['placement']['mean']>=-.30)
    d['eligible']=all(d['criteria'].values())
    print(d['criteria'],d['eligible'],flush=True)
    qfile=R/'holdout.npz'
    with qfile.open('xb') as g:np.savez_compressed(g,**pred)
    coeff=R/'fit.npz'
    with coeff.open('xb') as g:np.savez_compressed(g,**coefs)
    d.update(seconds=time.time()-start,cpu=time.process_time()-t0,peak_MiB=peak_mib(),
             outputs={f.name:digest(f) for f in [qfile,coeff]},train_sha256=hashlib.sha256(train).hexdigest())
    write(R/'result.json',d)
    print(digest(R/'result.json'),round(d['cpu'],1),d['peak_MiB'],flush=True)
if __name__=='__main__':run(sys.argv[1])

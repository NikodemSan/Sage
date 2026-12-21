"""One-core retrospective evaluation on pinned panels of competing quiet moves."""
from pathlib import Path
import os,sys,json,hashlib,time
for key in ('OMP_NUM_THREADS','NUMBA_NUM_THREADS','MKL_NUM_THREADS','OPENBLAS_NUM_THREADS'):os.environ[key]='1'
import chess, numpy as np, numba
R=Path(__file__).resolve().parent
D=R.parent
S=D/'net4-sibling-source/pilot'
T=D/'net4-sibling-train/run'
read=lambda p:json.loads(p.read_bytes())
pins={}
def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def hold(p,h=None):
    x=sha(p)
    if h:assert x==h,p
    pins[p.relative_to(D).as_posix()]=x
    return p

@numba.njit
def compute(rows,w,v,mg,eg,phase,material,mode):
    width=w.shape[1]
    n=v.shape[1]-1
    out=np.empty(len(rows),np.int32)
    a=np.empty((2,width),np.int32)
    for i in range(len(rows)):
        r=rows[i]
        ph=0; total=0; m=0; e=0; count=0
        for j in range(32):
            p=int(r[j])
            if p==768:break
            ph+=phase[p>>6];total+=material[p>>6];m+=mg[p];e+=eg[p]; count+=1
        ph=min(24,ph)
        base=(ph*m+(24-ph)*e)//24
        if r[35]:base=-base
        for view in range(2):
            black=view^r[35]
            sq=((r[34]>>8)^56) if black else (r[34]&255)
            start=(sq//16*2+(sq%8)//4)*768
            for k in range(width):a[view,k]=w[6144,k]
            for j in range(count):
                p=int(r[j])
                idx=start+(((p+384)%768)^56 if black else p)
                for k in range(width):a[view,k]+=w[idx,k]
            for k in range(width):a[view,k]=min(255,max(0,a[view,k]))
        head=v[min(7,(count-2)//4)]
        s=np.int64(head[n])*255*255
        if mode==0:
            for k in range(width):
                s+=a[0,k]*a[0,k]*head[k]+a[1,k]*a[1,k]*head[k+width]
        elif mode==1:
            h=width//2
            for k in range(h):
                s+=a[0,k]*a[0,k+h]*head[k]+a[1,k]*a[1,k+h]*head[k+h]
        else:
            for block in range(16):
                z=np.int64(head[2048+block])*65025
                for k in range(32*block,32*block+32):
                    u=a[0,k]*a[0,k+512]
                    v1=a[1,k]*a[1,k+512]
                    s+=u*head[k]+v1*head[k+512]
                    z+=u*head[k+1024]+v1*head[k+1536]
                q=min(255,max(0,(z+522240)//1044480))
                s+=q*q*head[2064+block]
        g=(base+(s*400)//(255**2*4096))*(208+total//120)//256
        out[i]=min(20000,max(-20000,g-g*r[33]//212))
    return out

def encode(fen):
    board=chess.Board(fen)
    a=sorted((p.piece_type-1+6*int(not p.color))*64+q for q,p in board.piece_map().items())
    assert 7<=len(a)<=32 and board.is_valid() and not board.is_check()
    return a+[768]*(32-len(a))+[0,board.halfmove_clock,board.king(True)|(board.king(False)<<8),int(not board.turn)]

def inputs():
    m=read(hold(S/'manifest.json','8228ff691c5b74ca4f546bb3aee71741ba75c2f94a38cddc96aaa8b8cad78f7a'))['arrays']['holdout']
    holdout=np.load(hold(S/'holdout.npy',m['sha256']))
    source=np.load(hold(S/'holdout.source.npy',m['source']['sha256']))
    prior=read(hold(T/'result.json','98d5507b8c891df641ca4162a2e1c5bb566e192a39a921ae01c630121432069e'))
    prior=dict(np.load(hold(T/'comparison.npz',prior['checksums']['comparison.npz'])))
    probe=read(hold(D/'net4-sibling-labels/probes.json','945695a62928e0531f3ec491fe6a0512f9bdda7f148f0408bfdab804bf64d769'))
    test=read(hold(D/'net4-width512/test.json','bc4ee21d3f80346a2cfe179212eb1bd0413b5d24d40b89c063f1bbaa0984e2f9'))
    assert len(test)==837 and len(probe)==1536 and holdout.shape==(100418,2,36)
    assert np.array_equal(prior['archive'],holdout[:,:,32].reshape(-1))
    assert np.array_equal(prior['holdout_frame'],source[:,0])
    assert np.array_equal(prior['sf18_frame'],[r['frame'] for r in probe])
    rows=np.concatenate((np.array([encode(r['fen']) for r in test],np.int16),
        np.array([encode(q[0]) for r in probe for q in r['child']],np.int16),
        holdout.reshape(-1,36)))
    assert ((rows[:,35]==0)|(rows[:,35]==1)).all()
    n=(rows[:,:32]!=768).sum(1)
    assert np.all((n>=7)&(n<=32)) and np.all(n[837::2]==n[838::2])
    assert np.max(rows[:,:32])<=768 and np.min(rows[:,:32])>=0
    assert np.all(np.diff((rows[:,:32]==768).astype(np.int8),axis=1)>=0)
    return rows,prior,n[837::2]

def assess(name,report,label,mode,net,rows):
    r=read(report)['scores'][label]
    hold(net,r['sha256'])
    z=dict(np.load(net,allow_pickle=False))
    assert np.array_equal(z['w1'][-1],z['b1'])
    w=z['w1'];v=z['w2'].reshape(8,-1).astype(np.int64)
    assert w.shape[0]==6145 and w.dtype==np.int16
    assert v.shape[1]==(2081 if mode==2 else (2*w.shape[1] if mode==0 else w.shape[1])+1)
    assert mode!=2 or w.shape[1]==1024
    pred=compute(rows,w,v,z['mg'],z['eg'],np.array([0,1,1,2,4,0]*2),np.array([100,320,330,500,900,0]*2),mode)
    assert r['exact']==837 and np.array_equal(pred[:837],r['per_row']),name
    return pred

def contrasts(y,ref,teacher,frames,counts):
    def gap(z):return z[1::2].astype(np.int64)-z[0::2]
    t=gap(teacher).clip(-300,300)
    groups,ix=np.unique(frames,return_inverse=True)
    assert len(groups)==16
    samples=np.random.default_rng(20122604).multinomial(len(groups),np.ones(len(groups))/len(groups),size=20000)
    def cost(z):return (.5-.5*np.sign(gap(z)*t))*np.abs(t)
    gain=cost(ref)-cost(y)
    def one(m):
        size=np.bincount(ix[m],minlength=len(groups))
        assert size.min()>0
        raw=np.bincount(ix[m],weights=gain[m],minlength=len(groups))
        ci=np.quantile((samples@raw)/(samples@size),[.025,.975])
        err=abs((y.astype(np.int64)-teacher)).reshape(-1,2)
        return dict(n=int(m.sum()),cost=float(cost(y)[m].mean()),gain=float(gain[m].mean()),
                    ci=ci.tolist(),positive_frames=int((raw>0).sum()),gap_mae=float(abs(gap(y)-t)[m].mean()),
                    child_mae=float(err[m].mean()),changes=int((np.sign(gap(y)[m])!=np.sign(gap(ref)[m])).sum()))
    return {k:one(m) for k,m in (('all',counts>=7),('7-20',counts<=20),('21-28',(counts>=21)&(counts<=28)),('29-32',counts>=29))}

def main(action):
    assert __debug__ and action=='group'
    now=time.process_time()
    hold(R/'SECONDARY.md');hold(Path(__file__))
    rows,z,counts=inputs()
    K=837+3072
    w=D/'net4-width512/fast/run-4'
    a=hold(w/'verified.json','6d105b7f11ea6f340c13c3f4dd0dde2aa87e6847dfd1bcc508cd44d09033afc5')
    p=D/'net4-product1024/fast/run-4'
    b=hold(p/'verified.json','283e5fecc342e3b465b7de7ab5ca7f031bcfb5d19b3670d65acfb6655e06e242')
    f=D/'net4-product2048/fast/run-4'
    c=hold(f/'verified.json','2ae00afed7b92bbcc97ead91a77796d40af46bc1bd6fc90a889fbf5c8d43880e')
    specs=[('epoch4',a,'epoch4',0,D/'net4-data-rebuild/fast/run',None),
        ('scaled',a,'h256_812m',0,D/'net4-scale812/fast/run-4','epoch4'),
        ('wide',a,'h512_812m',0,w,'epoch4'),('product',b,'product1024',1,p,'wide'),
        ('double',c,'product2048',1,f,'product')]
    pred={}
    if action=='group':
        old=read(hold(D/'net4-product-review12/earlier.json','ce5f0b5f0063a36aea456920a04e0eebf0dc6509b7697d6b5552581bee7a1a68'))
        for rel,h in old['files'].items():hold(D/rel,h)
        pred=dict(np.load(hold(D/'net4-product-review12/earlier.npz',old['predictions'])))
        d=D/'net4-product1024-group'
        gate=read(hold(D/(d.name+'-screen')/'gate.json'))
        assert read(hold(d/'pipeline.json'))['state']=='complete'
        live=d/'fast/run-4'
        specs=[('group',hold(live/'verified.json',gate['report']),'group1024',2,live,'product')]
    report={}
    for tag,rep,label,mode,root,parent in specs:
        y=assess(tag,rep,label,mode,root/'epoch-4.npz',rows)
        ref=pred[parent] if parent else y
        pred[tag]=y
        report[tag]={}
        for name,j,span,keys,nn in [('archive','archive',slice(K,None),'holdout_frame',counts[1536:]),
                ('500k','sf18_hi',slice(837,K),'sf18_frame',counts[:1536]),
                ('120k','sf18_lo',slice(837,K),'sf18_frame',counts[:1536])]:
            out=contrasts(y[span],ref[span],z[j],z[keys],nn)
            report[tag][name]=out
        print(tag,[(k,round(v['all']['cost'],3),round(v['all']['gain'],3)) for k,v in report[tag].items()],flush=True)
    witness=np.concatenate([z['parent_'+q] for q in ('test','teacher','holdout')])
    assert np.array_equal(pred['product'],witness)
    out=R/(action+'.npz')
    with out.open('xb') as fp:np.savez_compressed(fp,**{k:pred[k] for k in report})
    outj=dict(files=pins,results=report,predictions=sha(out),seconds_cpu=time.process_time()-now,
              python=sys.version,numpy=np.__version__,chess=chess.__version__,numba=numba.__version__)
    with out.with_suffix('.json').open('x') as w:json.dump(outj,w,indent=1,allow_nan=False)
    print(sha(out.with_suffix('.json')),round(outj['seconds_cpu'],2))
if __name__=='__main__':main(sys.argv[1])


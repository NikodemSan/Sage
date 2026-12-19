"""Read the existing game's parent boards, no engine calls. Python 3.14."""
import os
for name in ('NUMBA_NUM_THREADS', 'OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS'):
    os.environ[name]='1'
import gzip, hashlib, json, statistics, time, random
from pathlib import Path
import numpy as np
import chess
import numba as nb
from numba import njit

def load_data():
    root=Path(__file__).resolve().parent.parent
    folder=root/'width512-20261216'
    models=[root/'ryzen/scale812/fast/run-4/epoch-4.npz',folder/'training/fast/run-4/epoch-4.npz']
    tables=[]
    for path in models:
        z=np.load(path,allow_pickle=False)
        w=z['w1']
        assert np.array_equal(z['b1'],w[-1])
        assert json.loads(z['metadata'].item())['contract']['qa']==255
        print(w.shape,hashlib.sha256(path.read_bytes()).hexdigest())
        tables.append(w)
    moves=[]
    for path in sorted((folder/'competition/evidence').glob('cpu*/match.jsonl.gz')):
        with gzip.open(path) as f:
            for row in map(json.loads,f):
                if row['event']=='move' and row['engine']=='wide512':
                    moves.append(row['request']['fen'])
    assert len(moves)==8237
    print('calls',len(moves),'distinct first four FEN fields',len({' '.join(m.split()[:4]) for m in moves}))
    boards=[np.empty((len(moves),2,w.shape[1]),dtype=np.int32) for w in tables]
    pieces=np.empty(len(moves),dtype=np.int32)
    for j,fen in enumerate(moves):
        board=chess.Board(fen)
        pcs=board.piece_map()
        pieces[j]=len(pcs)
        for i,side in enumerate([board.turn,not board.turn]):
            mask=0 if side==chess.WHITE else 56
            k=board.king(side)^mask
            g=2*(k//16)+(k%8//4)
            idx=[g*768+64*(p.piece_type-1+6*(p.color!=side))+(sq^mask) for sq,p in pcs.items()]
            for w,b in zip(tables,boards):
                b[j,i]=w[idx].sum(axis=0,dtype=np.int32)+w[-1]
    for a in boards:
        for label,t in [('all',pieces>0),('21+',pieces>=21),('9-20',(pieces>8)&(pieces<21)),('<=8',pieces<=8)]:
            x=a[t]
            print(a.shape[2],label,len(x),'zero %',round(100*(x<=0).mean(),2),'saturated %',round(100*(x>=255).mean(),2),'active per side',round((x>0).sum(axis=2).mean(),1),'unused channels',int((x.max(axis=(0,1))<=0).sum()))
    return boards[-1],(pieces-2)//4,z['w2'].reshape(8,1025)[:,:1024].astype(np.float64)

# Isolated arithmetic estimates only. Frozen 512 inputs, mock output matrices.
@njit(fastmath=True,inline='never')
def original(us,them,wu,wt,h):
    t=0.0
    for k in range(h):
        a=min(255,max(0,us[k])); b=min(255,max(0,them[k]))
        t+=float(a*a)*wu[k]+float(b*b)*wt[k]
    return np.int64(t)

@njit(fastmath=True,inline='never')
def paired_direct(us,them,wu,wt,h):
    t=0.0
    for k in range(h//2):
        a=min(255,max(0,us[k]))*min(255,max(0,us[k+256]))
        b=min(255,max(0,them[k]))*min(255,max(0,them[k+256]))
        t+=float(a)*wu[k]+float(b)*wt[k]
    return np.int64(t)

@njit(fastmath=True,inline='never')
def projected(x,w,v,out,tmp,method,width,deep):
    method=nb.literally(method)
    width=nb.literally(width)
    deep=nb.literally(deep)
    # tmp is reusable scratch. w has one direct projection and width-1 hidden units.
    for j in range(width):
        tmp[j]=np.float32(0)
    for s in range(2):
        for k in range(256 if method==2 else 512):
            a=min(255,max(0,x[s,k]))
            if method==3 and a==0:
                continue
            if method==2:
                p=a*min(255,max(0,x[s,k+256]))
                offset=s*256+k
            else:
                p=a*a
                offset=s*512+k
            for j in range(width):
                tmp[j]+=np.float32(p)*w[offset,j]
    t=tmp[0]
    for j in range(1,width):
        tmp[j]=min(np.float32(1),max(np.float32(0),tmp[j]))
    if deep:
        for i in range(16):
            z=np.float32(0)
            for j in range(1,width):
                z+=v[i,j]*tmp[j]
            t+=min(np.float32(1),max(np.float32(0),z))*out[i]
    else:
        for j in range(1,width):
            t+=tmp[j]*out[j]
    return t


# Projection-major floats, loop over contiguous features. Stage clipped inputs once.
@njit(fastmath=True,inline='never')
def contiguous(x,w,v,out,tmp,features,method,width,deep):
    method=nb.literally(method)
    width=nb.literally(width)
    deep=nb.literally(deep)
    n=256 if method in (5,6) else 512
    if method==6:
        for k in range(256):
            a=min(np.int32(255),max(np.int32(0),x[0,k]))
            b=min(np.int32(255),max(np.int32(0),x[0,k+256]))
            c=min(np.int32(255),max(np.int32(0),x[1,k]))
            d=min(np.int32(255),max(np.int32(0),x[1,k+256]))
            features[k]=np.float32(np.int32(a*b))
            features[k+256]=np.float32(np.int32(c*d))
    for s in range(0 if method==6 else 2):
        for k in range(n):
            a=min(np.int32(255),max(np.int32(0),x[s,k]))
            if method in (5,6):
                b=min(np.int32(255),max(np.int32(0),x[s,k+n]))
                p=np.int32(a*b)
            else:
                p=np.int32(a*a)
            features[s*n+k]=np.float32(p)
    for j in range(width):
        total=np.float32(0)
        for k in range(n*2):
            total+=features[k]*w[j,k]
        tmp[j]=total
    t=tmp[0]
    for j in range(1,width):
        tmp[j]=min(np.float32(1),max(np.float32(0),tmp[j]))
    if deep:
        for i in range(16):
            z=np.float32(0)
            for j in range(1,width):
                z+=v[i,j]*tmp[j]
            t+=min(np.float32(1),max(np.float32(0),z))*out[i]
    else:
        for j in range(1,width):
            t+=tmp[j]*out[j]
    return t

@njit(fastmath=True)
def evaluate(xs,bs,heads,w,v,out,method,width,deep):
    method=nb.literally(method)
    width=nb.literally(width)
    deep=nb.literally(deep)
    scratch=np.empty(16,dtype=np.float32)
    total=0.0
    features=np.empty(1024,dtype=np.float32)
    for i in range(len(xs)):
        b=bs[i]
        if method==0:
            total+=original(xs[i,0],xs[i,1],heads[b,:512],heads[b,512:],512)
        elif method==1:
            total+=paired_direct(xs[i,0],xs[i,1],heads[b,:512],heads[b,512:],512)
        elif method>=5:
            total+=contiguous(xs[i],w[b],v[b],out[b],scratch,features,method,width,deep)
        else:
            total+=projected(xs[i],w[b],v[b],out[b],scratch,method,width,deep)
    return total

def measure(xs,bs,heads):
    print('numba',nb.__version__,'numpy',np.__version__)
    # Avoid dispatcher overhead from literal specialization in timings.
    rng=np.random.default_rng(142)
    def weights(shape,scale=1.0):
        return rng.standard_normal(shape,dtype=np.float32)*np.float32(scale)
    cfg=[('original',0,8,False),('pair only',1,8,False),('pair 7+1',2,8,False),('pair 7+1 ->16',2,8,True),('pair 15+1 ->16',2,16,True),('SC sparse 7+1 ->16',3,8,True),('SC dense 7+1 ->16',4,8,True)]
    cfg.extend([('pair contig 7+1',5,8,False),('pair contig 7+1 ->16',5,8,True),('pair contig 8+1',5,9,False),('pair contig 15+1 ->16',5,16,True),('SC contig 7+1 ->16',7,8,True)])
    cfg.extend([('pair contig 3+1 ->16',5,4,True),('SC contig 3+1 ->16',7,4,True),('pair contig 8+1 ->16',5,9,True)])
    cfg.extend([('pair unrolled 7+1 ->16',6,8,True),('pair unrolled 8+1',6,9,False),('pair unrolled 15+1 ->16',6,16,True)])
    calls={}
    for name,method,width,deep in cfg:
        args=(xs,bs,heads,weights((8,width,512 if method in (5,6) else 1024) if method>=5 else (8,512 if method==2 else 1024,width),1e-5),weights((8,16,width)),weights((8,16)),method,width,deep)
        ans=evaluate(*args)
        fn=list(evaluate.overloads.values())[-1].entry_point
        assert np.isfinite(ans) and abs(fn(*args)-ans)<1e-4
        # Independently check arithmetic on the first 32 recorded boards.
        _,_,_,mat,v,o,*_=args
        for ii in range(32):
            b=bs[ii]
            raw=np.clip(xs[ii].astype(np.float64),0,255)
            if method in (1,2,5,6):
                feat=(raw[:,:256]*raw[:,256:]).ravel()
            else:
                feat=(raw**2).ravel()
            if method in (0,1):
                expect=feat@heads[b].reshape(2,512)[:,:len(feat)//2].ravel()
            else:
                pro=mat[b]@feat if method>=5 else feat@mat[b]
                hidden=np.clip(pro[1:],0,1)
                expect=pro[0]+(np.clip(v[b,:,1:]@hidden,0,1)@o[b] if deep else hidden@o[b,1:width])
            actual=fn(xs[ii:ii+1],bs[ii:ii+1],*args[2:])
            assert abs(actual-expect)<(0.0001 if method>1 else 0.5), (name,actual,expect)
        calls[name]=(fn,args)
    times={name:[] for name in calls}
    order=list(calls)
    r=random.Random(1612)
    for _ in range(17):
        r.shuffle(order)
        for name in order:
            fn,args=calls[name]
            start=time.perf_counter_ns()
            fn(*args)
            times[name].append((time.perf_counter_ns()-start)/len(xs))
    for name,samples in times.items():
        print(name,'ns min median max',*[round(f(samples),1) for f in (min,statistics.median,max)])

if __name__=='__main__':
    measure(*load_data())

from pathlib import Path
import os,sys,ctypes,time,random,json,hashlib
R=Path(__file__).resolve().parent
P=R.parent/'net4-width512-regions11'
os.environ.update(SAGE_NUMBA_CACHE='0',NUMBA_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1')
assert ctypes.windll.kernel32.SetProcessAffinityMask(ctypes.c_void_p(-1),1<<4)
import numpy as np
from numba import njit
z=np.load(P/'k8/weights.npz')
w=z['w2'].reshape(8,-1)[:,:1024].astype(np.int64)
assert np.array_equal(z['w1'][-1],z['b1'])
bound=32*abs(z['w1'][:-1].astype(np.int64)).max()+abs(z['b1'].astype(np.int64)).max()
partial=abs(w).max()*65025
lanes=w.reshape(8,-1,16)
pos=(np.maximum(lanes,0).sum(axis=1)*65025).max()
neg=(np.minimum(lanes,0).sum(axis=1)*65025).min()
assert bound<32768 and max(partial,pos,-neg)<2**31 and (abs(w).sum(axis=1).max()+32768)*65025*400<2**53
QA=255
@njit(fastmath=True)
def base(us,them,wu,wt,h):
    t=0.0
    for k in range(h):
        a=min(QA,max(0,us[k])); b=min(QA,max(0,them[k]))
        t+=float(a*a)*wu[k]+float(b*b)*wt[k]
    return np.int64(t)
@njit
def wide(us,them,wu,wt,h):
    t=np.int64(0)
    for k in range(h):
        a=min(QA,max(0,us[k])); b=min(QA,max(0,them[k]))
        t+=np.int64(np.int32(a*a*wu[k]))+np.int64(np.int32(b*b*wt[k]))
    return t
@njit
def narrow(us,them,wu,wt,h):
    tmp=np.zeros(16,np.int32)
    for j in range(0,h,16):
        for i in range(16):
            k=i+j
            a=min(QA,max(0,us[k])); b=min(QA,max(0,them[k]))
            tmp[i]+=np.int32(a*a*wu[k]+b*b*wt[k])
    t=np.int64(0)
    for i in range(16):t+=tmp[i]
    return t
@njit
def direct(us,them,wu,wt,h):
    t=np.int64(0)
    for k in range(h):
        a=min(QA,max(0,us[k])); b=min(QA,max(0,them[k]))
        t+=np.int64(np.int32(a*a*wu[k]+b*b*wt[k]))
    return t
def bench(fn):
    @njit
    def f(x,w,y,n):
        for _ in range(n):
            for j in range(len(x)):
                row=w[j%8]
                y[j]=fn(x[j,:512],x[j,512:],row[:512],row[512:],512)
    return f
rng=np.random.default_rng(171230)
x=rng.integers(-1200,400,size=(1024,1024),dtype=np.int32)
x[:8]=np.where(w>0,255,0)
x[8:16]=np.where(w<0,255,0)
x[16:24]=255
x[24:32]=-24976
want=(x.astype(np.int64).clip(0,255)**2*w[np.arange(len(x))%8]).sum(axis=1)
y=np.zeros(len(x),np.int64)
methods={}
for name,fn in [('original',base),('packed',base),('wide',wide),('direct',direct),('narrow',narrow)]:
    a=x if name=='original' else x.astype(np.int16)
    b=w.astype(np.float64 if fn==base else np.int16)
    f=bench(fn)
    f(a,b,y,1)
    assert np.array_equal(y,want)
    methods[name]=(f,a,b)
times={k:[] for k in methods}
rnd=random.Random(171230)
for rep in range(15):
    keys=list(methods)
    rnd.shuffle(keys)
    for k in keys:
        f,a,b=methods[k]
        start=time.perf_counter_ns()
        f(a,b,y,48)
        times[k].append((time.perf_counter_ns()-start)/(48*len(a)))
        assert np.array_equal(y,want)
median={k:float(np.median(t)) for k,t in times.items()}
choice=min([k for k in median if k!='original'],key=median.get)
if median['packed']<median[choice]*1.05:choice='packed'
print(median,choice)
(R/'micro.json').write_text(json.dumps(dict(median=median,choice=choice,ns=times,bounds=[int(a) for a in (bound,partial,pos,neg)]),indent=1))

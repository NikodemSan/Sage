"""NNUE output head: current int64 loop vs an int32-squared variant (identical result)."""
import numpy as np, time
from numba import njit, int64, int32
QA=255
rng=np.random.default_rng(0)
h=256
z=np.load('../weights.npz'); w2=np.ascontiguousarray(z['w2'].astype(np.int16))
acc=rng.integers(-100,400,(2,h)).astype(np.int32)
@njit
def head_cur(acc,w2,offset,rep):
    t=np.int64(0)
    for r in range(rep):
        total=np.int64(0)
        for k in range(h):
            a=np.int64(min(QA,max(0,acc[0,k])))
            b=np.int64(min(QA,max(0,acc[1,k])))
            total+=a*a*np.int64(w2[offset+k])+b*b*np.int64(w2[offset+h+k])
        t+=total
    return t
@njit
def head_new(acc,w2,offset,rep):
    t=np.int64(0)
    for r in range(rep):
        total=np.int64(0)
        for k in range(h):
            a=min(QA,max(0,acc[0,k])); b=min(QA,max(0,acc[1,k]))
            # a*a <= 65025 fits int32; product with int16 weight fits in int32 range? 65025*32767 > 2^31, so widen once
            total+=np.int64(a*a)*w2[offset+k]+np.int64(b*b)*w2[offset+h+k]
        t+=total
    return t
@njit
def head_f32(acc,w2f,offset,rep):
    t=0.0
    for r in range(rep):
        total=np.float32(0)
        for k in range(h):
            a=np.float32(min(QA,max(0,acc[0,k]))); b=np.float32(min(QA,max(0,acc[1,k])))
            total+=a*a*w2f[offset+k]+b*b*w2f[offset+h+k]
        t+=total
    return t
print('maxabs w2', np.abs(w2).max())
w2f=w2.astype(np.float32)
assert head_cur(acc,w2,0,1)==head_new(acc,w2,0,1)
R=200000
for f,args in ((head_cur,(acc,w2,0,R)),(head_new,(acc,w2,0,R)),(head_f32,(acc,w2f,0,R))):
    f(*args[:3],10); t=time.perf_counter(); f(*args); print(f.__name__, f'{(time.perf_counter()-t)/R*1e9:.1f} ns/eval-head')

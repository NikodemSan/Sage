import os,sys,time
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from common import *
from numba import njit
import zengine, zeval as ze
E=zengine.Engine(os.path.join(ROOT,'weights.npz'))
E.set_position('r1bqkbnr/pppp1ppp/2n5/4p3/4P3/5N2/PPPP1PPP/RNBQKB1R w KQkq - 2 3')
@njit(cache=False)
def loop3d(acc,ply,side,w2,off,h):
    total=np.int64(0)
    for k in range(h):
        a=np.int64(min(255,max(0,acc[ply,side,k]))); b=np.int64(min(255,max(0,acc[ply,side^1,k])))
        total+=a*a*np.int64(w2[off+k])+b*b*np.int64(w2[off+h+k])
    return total
@njit(cache=False)
def loopslice(acc,ply,side,w2,off,h):
    a0=acc[ply,side]; a1=acc[ply,side^1]; wa=w2[off:off+h]; wb=w2[off+h:off+2*h]
    total=np.int64(0)
    for k in range(h):
        a=min(255,max(0,a0[k])); b=min(255,max(0,a1[k]))
        total+=np.int64(a*a*np.int32(wa[k])+0)+np.int64(b*b*np.int32(wb[k]))
    return total
@njit(cache=False)
def bench(which,acc,w2,n):
    s=0
    for i in range(n):
        side=i&1
        if which==0: s+=loop3d(acc,0,side,w2,0,256)
        else: s+=loopslice(acc,0,side,w2,0,256)
    return s
for w in (0,1): bench(w,E.acc,E.w2,10)
print('equal:',bench(0,E.acc,E.w2,1000)==bench(1,E.acc,E.w2,1000))
N=3_000_000
for rep in range(2):
    for w in (0,1):
        t=time.perf_counter(); bench(w,E.acc,E.w2,N); print(['3d-index int64 (current)','1d-slice int32 products'][w], f'{(time.perf_counter()-t)/N*1e9:.0f} ns')

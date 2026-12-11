import os,sys,time
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from common import *
import numba
from numba import njit, int64, int32, int16
import zengine, zeval as ze, zboard as zb
E=zengine.Engine(os.path.join(ROOT,'weights.npz'))
E.set_position('r1bqkbnr/pppp1ppp/2n5/4p3/4P3/5N2/PPPP1PPP/RNBQKB1R w KQkq - 2 3')
evaluate=ze.evaluate; rebuild=ze.rebuild_side
@njit(cache=False)
def bench_eval(bd,st,acc,w1,w2,b2,tm,te,n):
    s=0
    for i in range(n): s+=evaluate(bd,st,1,tm,te,acc,0,w1,w2,b2)
    return s
@njit(cache=False)
def bench_rebuild(bd,acc,w1,n):
    for i in range(n): rebuild(bd,acc,0,0,w1)
@njit(cache=False)
def bench_delta(acc,w1,n):
    # one 256-wide add of a feature row (incremental update unit)
    h=w1.shape[1]
    for i in range(n):
        for k in range(h): acc[1,0,k]=acc[0,0,k]+w1[100+(i&7),k]-w1[200,k]
@njit(cache=False)
def out_i32(a0,a1,w2,off,h):
    # alternative output layer: int32 products, int64 accumulation per element
    t=np.int64(0)
    for k in range(h):
        x=min(255,max(0,a0[k])); y=min(255,max(0,a1[k]))
        t+=np.int64(x*x*np.int32(w2[off+k])) + np.int64(y*y*np.int32(w2[off+h+k]))
    return t
@njit(cache=False)
def out_i64(a0,a1,w2,off,h):
    t=np.int64(0)
    for k in range(h):
        a=np.int64(min(255,max(0,a0[k]))); b=np.int64(min(255,max(0,a1[k])))
        t+=a*a*np.int64(w2[off+k])+b*b*np.int64(w2[off+h+k])
    return t
@njit(cache=False)
def out_f32(a0,a1,w2f,off,h):
    t=np.float32(0)
    for k in range(h):
        x=np.float32(min(255,max(0,a0[k]))); y=np.float32(min(255,max(0,a1[k])))
        t+=x*x*w2f[off+k]+y*y*w2f[off+h+k]
    return t
@njit(cache=False)
def bench_out(fn_id,acc,w2,w2f,n):
    h=256; s=0.0
    a0=acc[0,0,:h].copy(); a1=acc[0,1,:h].copy()
    for i in range(n):
        if fn_id==0: s+=out_i32(a0,a1,w2,0,h)
        elif fn_id==2: s+=out_i64(a0,a1,w2,0,h)
        else: s+=out_f32(a0,a1,w2f,0,h)
    return s
args=(E.bd,E.st,E.acc,E.w1,E.w2,E.b2,E.tbl_mg,E.tbl_eg)
bench_eval(*args,10); bench_rebuild(E.bd,E.acc.copy(),E.w1,10); bench_delta(E.acc.copy(),E.w1,10)
w2f=E.w2.astype(np.float32); bench_out(0,E.acc,E.w2,w2f,10); bench_out(1,E.acc,E.w2,w2f,10)
N=2_000_000
t=time.perf_counter(); bench_eval(*args,N); te=(time.perf_counter()-t)/N
ac=E.acc.copy(); t=time.perf_counter(); bench_rebuild(E.bd,ac,E.w1,200000); tr=(time.perf_counter()-t)/200000
t=time.perf_counter(); bench_delta(ac,E.w1,N); td=(time.perf_counter()-t)/N
t=time.perf_counter(); bench_out(0,E.acc,E.w2,w2f,N); to=(time.perf_counter()-t)/N
t=time.perf_counter(); bench_out(1,E.acc,E.w2,w2f,N); tf=(time.perf_counter()-t)/N
print(f'evaluate (acc ready, output layer+scaling) {te*1e9:.0f} ns; rebuild_side (32 pieces) {tr*1e9:.0f} ns; one 256-wide add/sub delta {td*1e9:.0f} ns')
bench_out(2,E.acc,E.w2,w2f,10); t=time.perf_counter(); bench_out(2,E.acc,E.w2,w2f,N); t64=(time.perf_counter()-t)/N
a0=E.acc[0,0,:256].copy(); a1=E.acc[0,1,:256].copy(); print('i32==i64 exact:',out_i32(a0,a1,E.w2,0,256)==out_i64(a0,a1,E.w2,0,256))
print(f'current-style int64 output loop alone {t64*1e9:.0f} ns')
print(f'alt output layer int32-products {to*1e9:.0f} ns; float32 {tf*1e9:.0f} ns')
# accumulator magnitude over random positions
mx=0; clip_hi=0; clip_lo=0; tot=0
for b in random_positions(500,seed=3,maxply=120,capture_bias=0.3):
    E.game_hashes=[]; E.set_position(b.fen()); a=E.acc[0,:,:256]
    mx=max(mx,int(np.abs(a).max())); clip_hi+=(a>255).sum(); clip_lo+=(a<0).sum(); tot+=a.size
print('max |acc| over 500 random positions',mx,' frac>QA',clip_hi/tot,' frac<0',clip_lo/tot)
#print('llvm vectorised? check via inspect_asm count of ymm in evaluate:', sum(l.count('ymm') for l in [list(ze.evaluate.inspect_asm().values())[0]]))

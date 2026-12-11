"""Latency of a TT probe: two separate 64MB arrays (current) vs one interleaved array."""
import numpy as np, time
from numba import njit
N=1<<23
rng=np.random.default_rng(1)
k=rng.integers(0,2**62,N,dtype=np.int64); d=rng.integers(0,2**40,N,dtype=np.int64)
inter=np.empty(2*N,np.int64); inter[0::2]=k; inter[1::2]=d
@njit
def sep(k,d,n,seed):
    x=seed; acc=0
    for i in range(n):
        idx=(x*6364136223846793005+1442695040888963407)&(N-1)
        a=k[idx]
        if a==x: acc+=1
        b=d[idx]
        x=(a^b)&0x7FFFFFFFFFFF
    return acc+x
@njit
def itl(t,n,seed):
    x=seed; acc=0
    for i in range(n):
        idx=(x*6364136223846793005+1442695040888963407)&(N-1)
        a=t[2*idx]
        if a==x: acc+=1
        b=t[2*idx+1]
        x=(a^b)&0x7FFFFFFFFFFF
    return acc+x
sep(k,d,10,1); itl(inter,10,1)
M=2_000_000
for r in range(3):
    t=time.perf_counter(); sep(k,d,M,r+3); t1=time.perf_counter()-t
    t=time.perf_counter(); itl(inter,M,r+3); t2=time.perf_counter()-t
    print(f'separate arrays: {t1/M*1e9:6.1f} ns/probe   interleaved: {t2/M*1e9:6.1f} ns/probe')

"""Compatibility pilot for native recursion over fixed-size views."""
from pathlib import Path
import sys,os
R=Path(__file__).resolve().parent
sys.path.insert(0,str(R.parent/'net4-product-integer'))
from resource_lane import pin
pin(8)
import numpy as np
from numba import from_dtype,njit,int64,int32
D=np.dtype([('mvbuf',np.int32,(130,256)),('st',np.int32,(16,)),('tt',np.int64,(16777216,))],align=True)
T=from_dtype(D)
@njit(int64(int32[:,::1],int32[::1],int64[::1],int64))
def use(m,s,t,i):
    m[i,1]=i+1
    s[4]+=1
    t[-2]+=i
    return m[i,1]
@njit(int64(T[::1],int64))
def f(work,depth):
    state=work[0]
    a=state['mvbuf'][:]
    b=state['st'][:]
    t=state['tt'][:]
    if depth<1:return 0
    v=use(a,b,t,depth)
    return v+f(work,depth-1)
w=np.zeros(1,dtype=D)
assert f(w,120)==7380 and w[0]['st'][4]==120 and w[0]['tt'][-2]==7260 and w[0]['mvbuf'][119,1]==120
print('ok',w.nbytes)

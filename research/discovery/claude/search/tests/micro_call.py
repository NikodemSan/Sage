"""Cost of a recursive njit call carrying negamax's 23-argument signature vs a 3-argument one."""
import numpy as np, time
from numba import njit, int8, int16, int32, int64, float64, boolean
sig = int64(int8[::1], int32[::1], int32[:, ::1], int64[::1], int32[:, ::1], int32[:, ::1], int64, int64, int64, int64[::1], float64[::1], int64[::1], int64[::1], int32[:, ::1], int32[:, ::1], int64, int32[:, ::1], int32[:, ::1], int32[:, :, ::1], int16[:, ::1], int16[::1], int32, boolean)
@njit(sig)
def big(bd, st, undo, hs, mvbuf, scbuf, depth, alpha, beta, sinfo, tinfo, tt_key, tt_data, killers, history, mode, tbl_mg, tbl_eg, acc, w1, w2, b2, can_null):
    sinfo[0]+=1
    if depth<=0: return 0
    s=0
    for i in range(2):
        s+=big(bd, st, undo, hs, mvbuf, scbuf, depth-1, alpha, beta, sinfo, tinfo, tt_key, tt_data, killers, history, mode, tbl_mg, tbl_eg, acc, w1, w2, b2, can_null)
    return s+1
@njit(int64(int64[::1], int64))
def small(sinfo, depth):
    sinfo[0]+=1
    if depth<=0: return 0
    s=0
    for i in range(2): s+=small(sinfo, depth-1)
    return s+1
a=lambda *s,dt=np.int32: np.zeros(s,dt)
args=[a(120,dt=np.int8),a(16),a(128,4),a(1000,dt=np.int64),a(130,256),a(130,256),0,0,0,a(32,dt=np.int64),a(2,dt=np.float64),a(16,dt=np.int64),a(16,dt=np.int64),a(130,2),a(13,120),1,a(13,64),a(13,64),a(130,2,272),a(6145,256,dt=np.int16),a(4104,dt=np.int16),np.int32(0),True]
D=20
for r in range(3):
    args[9][0]=0; args[6]=D; t=time.perf_counter(); big(*args); tb=time.perf_counter()-t; nb=args[9][0]
    s=np.zeros(4,np.int64); t=time.perf_counter(); small(s,D); ts=time.perf_counter()-t; ns=s[0]
    print(f'23-arg call: {tb/nb*1e9:.1f} ns/call   2-arg call: {ts/ns*1e9:.1f} ns/call')

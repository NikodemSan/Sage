from pathlib import Path
import numpy as np
from numba import njit
from policy_core import context, score, history_value, combine

with np.load(Path(__file__).with_name('policy.npz'),allow_pickle=False) as net:
    EMB=net['embedding']
    OFFSET=net['offset']
    PROJ=net['proj']
    SQUARE_B=net['square']
    DELTA=net['delta']
    CONTACT=net['contact']
    BLEND=net['blend']
assert EMB.shape==(1536,192) and OFFSET.shape==(192,) and PROJ.shape==(768,192)
assert SQUARE_B.shape==(768,) and DELTA.shape==(4096,) and CONTACT.shape==(4536,)
assert BLEND.shape==(253,) and 0<BLEND[-1]<=8192
assert all(x.dtype==np.int16 for x in (EMB,PROJ,OFFSET,BLEND))
assert all(x.dtype==np.int32 for x in (SQUARE_B,DELTA,CONTACT))


@njit(cache=True)
def guide(bd,side,mv,sc,i,n,history,cont,prev_pt,prev2_pt):
    # All hash moves and good captures have already had their chance.
    index=np.empty(256,np.int32)
    length=0
    for j in range(i,n):
        if not (mv[j]&((1<<17)|(7<<14))):
            index[length]=j
            length+=1
    if length<=1:return False
    a=np.empty(240,np.int16)
    h=context(bd,a,side,EMB,OFFSET)
    prior=np.empty(256,np.int32)
    hist=np.empty(256,np.int32)
    order=np.empty(256,np.int32)
    for k in range(length):
        j=index[k]
        m=mv[j]
        raw=sc[j]
        special=1 if raw==90000000 else 2 if raw==89000000 else 3 if raw==88000000 else 0
        fr=m&127
        to=(m>>7)&127
        pt=bd[fr]*120+to
        c1=cont[prev_pt,pt] if prev_pt>=0 else 0
        c2=cont[prev2_pt,pt] if prev2_pt>=0 else 0
        hist[k]=history_value(BLEND,special,history[side,fr*120+to],c1,c2)
        prior[k]=score(bd,a,side,m,h,PROJ,SQUARE_B,DELTA,CONTACT)
    combine(hist,prior,length,int(BLEND[252]),order)
    for k in range(length):
        j=index[k]
        sc[j]=order[k]+int(sc[j]>=88000000)
    return True

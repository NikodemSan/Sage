"""Sage quiet policy. The value network and hash moves are independent."""
import math
import numpy as np
from numba import njit
from geometry import attacks, feature, category

DIRS = np.array([21+i%8+10*(i//8) for i in range(64)],np.int32)
SQUARE = np.full(120,-1,np.int32)
SQUARE[DIRS]=np.arange(64,dtype=np.int32)
# Anchor history bins at the same boundaries as the search snapshot study.
LIMITS = (30,95,225,450,825,1400,2200,3300,4700,6400,8500,11100,14800,20500)
U = np.arange(49153)
BIN = np.asarray(np.searchsorted(LIMITS,U,side='left') + (U>0),np.int8)
Q = 524288
SCALE = 2048
SHIFT = math.log(3)*SCALE


@njit(cache=True)
def context(bd,a,side,embedding,offset):
    attacks(bd,a)
    h=np.empty(192,np.int32)
    for k in range(192):h[k]=offset[k]
    for sq in range(64):
        org=DIRS[sq]
        if bd[org]:
            f=feature(bd,a,side,sq,org)
            for k in range(192):h[k]+=embedding[f,k]
    for k in range(192):h[k]=min(512,max(0,h[k]))
    return h


@njit(cache=True)
def score(bd,a,side,move,h,proj,square,delta,contact):
    fr=move&127
    to=(move>>7)&127
    pc=bd[fr]-1-6*side
    f=SQUARE[fr]^(56*side)
    t=SQUARE[to]^(56*side)
    c=category(bd,a,side,fr,to,abs(fr-to)==2 and pc==5)
    x=pc*64+f
    y=384+pc*64+t
    v=np.int32(0)
    for k in range(192):
        v=np.int32(v+np.int32(h[k]*np.int32(proj[x,k]+proj[y,k])))
    return int(v)+square[x]+square[y]+delta[f*64+t]+contact[c]


@njit(inline='always')
def binned(x):
    return 15-BIN[-x] if x<0 else 15+BIN[x]


@njit(inline='always')
def history_value(w,special,h,c1,c2):
    b=binned(h+c1+c2)
    return (int(w[special])+w[4+binned(h)]+w[35+binned(c1)]+w[66+binned(c2)]
            +w[97+b]+w[128+special*31+b])


@njit(cache=True)
def combine(history,logits,n,slope,dst):
    # log P(move|history,board) - log P(move|history) isolates the new
    # evidence after accounting for a strong or weak set of alternatives.
    high_h=high_c=-2147483648
    for j in range(n):
        hj=history[j]
        change=(np.int64(logits[j])*slope+Q//2)//Q
        dst[j]=max(-2097152,min(2097151,hj+change))
        high_c=max(high_c,dst[j])
        high_h=max(high_h,hj)
    zh=zc=0.
    for j in range(n):
        zh+=math.exp((history[j]-high_h)/SCALE)
        zc+=math.exp((dst[j]-high_c)/SCALE)
    shift=high_h-high_c+SCALE*math.log(zh/zc)
    for j in range(n):
        v=dst[j]
        signal=v-history[j]+shift
        bonus=1 if signal>=SHIFT else -1 if signal<=-SHIFT else 0
        # Scale the new order, leaving low bits for reduction and killer flags.
        dst[j]=8*v+2*(bonus+1)

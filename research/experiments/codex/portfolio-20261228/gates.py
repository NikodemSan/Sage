"""Sensitivity model for development costs. This is not an Elo estimate or an SPRT."""
import csv, sys, math
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import numpy as np
from inventory import HERE, table

OUTCOMES=np.arange(5,dtype=float)/4.0


def rescale(h,elo):
    # Smallest KL tilt on the support of the original pair histogram for the requested mean.
    target=1/(1+10**(-elo/400))
    def pmf(x):
        weights=h*np.exp(x*(OUTCOMES-0.5))
        return weights/weights.sum()
    lo,hi=-50.,50.
    for _ in range(80):
        mid=(lo+hi)/2
        if pmf(mid)@OUTCOMES<target:lo=mid
        else:hi=mid
    p=pmf(mid)
    assert abs(p@OUTCOMES-target)<1e-10
    return p



def convolve(p,n):
    x=np.array([1.])
    for _ in range(n):x=np.convolve(x,p)
    return x

def decision_floor(units,twos,alpha=.025):
    # Score randomization under exchangeability within each independent opening pair.
    d=np.convolve(convolve(np.array([.5,0,.5]),units),convolve(np.array([.5,0,0,0,.5]),twos))
    return int(np.searchsorted(np.cumsum(d),1-alpha,side='left'))-units-2*twos+1

def prospect(p,n,minimum=6):
    # Integrate over number of size-1 and size-2 non-neutral opening-pair differences.
    from math import comb
    a,b,c=p[1]+p[3],p[0]+p[4],p[2]
    assert a>0 and c>0
    first=np.array([p[1]/a,0,p[3]/a])
    second=np.array([p[0]/b,0,0,0,p[4]/b]) if b>0 else np.array([.5,0,0,0,.5])
    total=win=0.
    for j in range(n+1):
        u=comb(n,j)*b**j*(1-b)**(n-j)
        if u<1e-14:continue
        q2=convolve(second,j)
        for i in range(n-j+1):
            w=u*comb(n-j,i)*(a/(1-b))**i*(c/(1-b))**(n-j-i)
            if w<1e-14:continue
            total+=w
            need=max(minimum,decision_floor(i,j))
            q=np.convolve(convolve(first,i),q2)
            win+=w*q[i+2*j+need:].sum()
    assert abs(total-1)<1e-9
    return win

def main():
    with (HERE/'matches.tsv').open(encoding='utf-8') as f:
        data={r['trial']:np.array([int(r[k]) for k in ['pair0','pair0.5','pair1','pair1.5','pair2']])
              for r in csv.DictReader(f,delimiter='\t') if r['reference']=='product' or r['trial'] in ('product','product-fresh')}
    fast=sum(h for k,h in data.items() if not (k.endswith('-long') or k=='product-fresh'))
    long=sum(h for k,h in data.items() if k.endswith('-long') or k=='product-fresh')
    assert long.sum()==540
    print('fast',fast,'long',long)
    rows=[]
    for r in (-10,0,5,10,15,20,25,30):
        f=convolve(rescale(fast,r),150)
        fwin=f.copy()
        fwin[:301]=0.
        survive=fwin.sum()
        reach=np.convolve(f,fwin)[624:].sum()
        p=rescale(long,r)
        rep=convolve(p,180)[375:].sum()
        new=prospect(p,180)
        rows.append([r,*(round(x,6) for x in (survive,reach,rep,reach*rep,new))])
    table('gates.tsv','assumed_both_elo fast_continue fast_points_upper long_points_upper both_upper direct_test'.split(),rows)
    # Newcomers would have to reach a high fixed target even in a low-variance match.
    assert rows[1][-1]<=.0250001

if __name__=='__main__':main()

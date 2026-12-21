"""Sensitivity model for development costs. This is not an Elo estimate or an SPRT."""
import csv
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


def main():
    with (HERE/'matches.tsv').open(encoding='utf-8') as f:
        models={r['trial']:np.array([int(r[k]) for k in ['pair0','pair0.5','pair1','pair1.5','pair2']])
                for r in csv.DictReader(f,delimiter='\t') if r['games']=='600'}
    assert len(models)==6
    result=[]
    for rating in (-10,0,5,10,15,20,25):
        for origin,hist in models.items():
            p=rescale(hist,rating)
            dist=np.array([1.0])
            for n in range(1,301):
                dist=np.convolve(dist,p)
                if n in (100,150):
                    prob=dist[:2*n+1].sum()
                    result.append((rating,origin,n,round(float(prob),6),round(600-float(prob)*(600-2*n),2)))
    table('sensitivity.tsv',('assumed_fast_elo','dispersion_from','opening_pairs','p_stop_at_or_below_half','mean_games'),result)


if __name__=='__main__':
    assert __debug__
    main()

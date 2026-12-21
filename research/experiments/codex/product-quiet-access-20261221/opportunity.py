"""Opportunity ceilings in A. No assessment of a learned ordering on B here."""
import os
os.environ['OPENBLAS_NUM_THREADS'] = '1'
os.environ['OMP_NUM_THREADS'] = '1'
import numpy as np
from build import R, read, save, sha
from collect import path


def groups(x):
    first = np.flatnonzero(np.r_[True, x[1:,39]!=x[:-1,39]])
    sizes = np.diff(np.r_[first,len(x)])
    def any_of(flag):
        return np.logical_or.reduceat(flag, first)
    done = x[first,36]!=0
    cap = any_of((x[:,28]<0) | (x[:,30]<0))
    many = sizes >= 2
    full = x[:,27]>x[:,7]
    high = x[:,29]>x[:,7]
    passed = full & high
    failed = ~full & ~high
    rank = np.arange(len(x)) - np.repeat(first,sizes)
    natural = x[first,35] > x[first,7]
    pruned = any_of(passed & (x[:,31]==1))
    tried = any_of(passed & (x[:,31]==2))
    first_failure = failed[first]
    pass_any = any_of(passed)
    pruned_miss = ~natural & pruned
    assert not any_of((x[:,31]==0)&np.repeat(done & ~natural,sizes)).any()
    stats = dict(stable_exists=pass_any, first_success=passed[first], first_three=any_of((rank<3)&passed),
                 first_fails_later_pass=first_failure & pass_any,
                 ordinary_cut=natural, ordinary_quiet_cut=any_of((x[:,31]==2)&(x[:,32]>x[:,7])) & natural,
                 pruned_miss=pruned_miss, tried_miss=~natural & tried, both_miss=pruned_miss & tried,
                 solely_pruned=pruned_miss & ~tried, solely_tried=~natural & ~pruned & tried,
                 first_unresolved=~(passed[first] | failed[first]),
                 all_pruned=~any_of(x[:,31]==2),
                 pruned_and_none_tried=pruned_miss & ~any_of(x[:,31]==2),
                 stable_after_3=pass_any & ~any_of((rank<3)&passed))
    parts = {'all':np.ones(len(first),bool), 'crowded':(x[first,10]>=21)&(x[first,10]<=28),
             'shallow':x[first,3]==3,'deeper':x[first,3]>=4}
    out = {}
    for tag, take in parts.items():
        mask = done & ~cap & many & take
        out[tag] = dict(nonempty=int(take.sum()), capped=int((take & cap).sum()),
                        eligible=int(mask.sum()), legal_actions=int(sizes[mask].sum()),
                        **{k:int(v[mask].sum()) for k,v in stats.items()})
    return out


def recount(per, tag):
    keys = list(per[0][tag])
    matrix = np.array([[i[tag][k] for k in keys] for i in per],np.float64)
    totals = matrix.sum(0)
    rng = np.random.default_rng(21122654)
    n = len(per)
    draws = rng.multinomial(n, np.full(n,1/n), 20000) @ matrix
    i = keys.index('eligible')
    assert totals[i]>0 and (draws[:,i]>0).all()
    out = dict(counts={k:int(v) for k,v in zip(keys,totals)}, rates={})
    for j,k in enumerate(keys):
        if k in ('nonempty','eligible','capped','legal_actions'):
            continue
        out['rates'][k] = dict(rate=float(totals[j]/totals[i]), roots=int((matrix[:,j]>0).sum()),
            interval=np.quantile(draws[:,j]/draws[:,i],[.025,.975]).tolist())
    return out


def main():
    recorded = read(R/'all.json')
    assert sha(R/'inputs.json') == recorded['manifest']
    cases = read(R/'roots.json')
    per = []
    for t,record in zip(cases,recorded['logs'],strict=True):
        if t['group']!='A':
            continue
        assert record['slot']==t['slot'] and record['group']=='A'
        p = path(t).with_suffix('.npz')
        assert sha(p)==record['sha']
        with np.load(p,allow_pickle=False) as ar:
            summary=groups(ar['x'])
        assert summary['all']['nonempty']==record['nonempty']
        per.append(dict(slot=t['slot'],**summary))
    assert len(per)==240
    tabs = {tag:recount(per,tag) for tag in ('all','crowded','shallow','deeper')}
    a=tabs['all']
    v=a['counts']
    go = (v['eligible']>=5000 and 100*v['capped']<v['nonempty']
          and v['first_fails_later_pass']*20>=v['eligible'] and v['pruned_miss']*200>=v['eligible']
          and v['pruned_miss']>=60 and a['rates']['pruned_miss']['roots']>=30)
    result = dict(manifest=sha(R/'inputs.json'), collection=sha(R/'all.json'),
                  code=sha(R/'opportunity.py'), A=tabs, fit_one_predictor=go, roots=per)
    p=R/'opportunity.json'
    if p.exists():
        assert read(p)==result
    else:
        save(p,result)
    print('permit one fit',go)
    for k in tabs:
        print(k,tabs[k]['counts']['eligible'],{tag:tabs[k]['rates'][tag] for tag in
                ('first_fails_later_pass','pruned_miss')})


if __name__ == '__main__':
    assert __debug__
    main()

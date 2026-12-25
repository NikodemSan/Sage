"""Freeze on A. Then evaluate fixed integer scores on B, preserving all root counts."""
from menus import (Q, R, read, store, source, sha, np, features, roots, menu,
                   SIZE, env)
from reference import check
import sys
import hashlib

FILES='PLAN.md fit.py quiet.py menus.py reference.py score.py recount.py coefficients.json'
HOLD='37b5668fba92841b73ea5b1eb24b961d85fd303e9ee82eddfdb9d7023bedbf90'
NAMES=('all','crowded','d3','deeper')
MEASURES=(('first','possible'),('three','possible'),('first','menus'),('rescue','hard'))


def table():
    p = R/'coefficients.json'
    assert sha(p) == HOLD
    j = read(p)
    assert source('PLAN.md fit.py quiet.py menus.py') == j['code']
    assert j['input'] == sha(Q/'all.json')
    w = np.asarray(j['coefficients'],np.int16)
    assert len(w)==SIZE and hashlib.sha256(w.tobytes()).hexdigest()==j['table_sha256']
    return w


def count(slot,x,w):
    f = features(x)
    checks = check(slot,x,f)
    score = w[f].sum(axis=1,dtype=np.int32)
    start,size,valid,yes,no = menu(x)
    def reduce(flag):
        return np.logical_or.reduceat(flag,start)
    possible = reduce(yes)
    pruned = yes & (x[:,31]==1)
    hard = reduce(pruned) & (x[start,35]<=x[start,7]) & reduce(x[:,31]==2)
    top = np.maximum.reduceat(score,start)
    tied = np.add.reduceat((score==np.repeat(top,size)).astype(np.int64),start)>1
    order = np.lexsort((-score,x[:,39]))
    assert np.array_equal(x[order,39],x[:,39])
    ranks = np.arange(len(x))-np.repeat(start,size)
    new_rank = np.empty_like(ranks)
    new_rank[order] = ranks
    old1 = yes[start]
    new1 = yes[order[start]]
    old3 = reduce(yes & (ranks < 3))
    new3 = reduce(yes & (new_rank < 3))
    oldhard = hard & reduce(pruned & (ranks < 3))
    newhard = hard & reduce(pruned & (new_rank < 3))
    vals = dict(possible=possible,hard=hard,tied=tied,
                changed=order[start]!=start,old_first=old1,new_first=new1,
                retained=old1 & new1,lost=old1 & ~new1,gained=~old1 & new1,
                old_three=old3,new_three=new3,old_rescue=oldhard,new_rescue=newhard)
    masks = [valid,valid & (x[start,10]>=21) & (x[start,10]<=28),
             valid & (x[start,3]==3),valid & (x[start,3]>=4)]
    out = dict(slot=slot,reference=checks,actions=len(x),
               score_sha256=hashlib.sha256(score.tobytes()).hexdigest())
    for part,mask in zip(NAMES,masks,strict=True):
        out[part] = dict(menus=int(mask.sum()),options=int(size[mask].sum()),
                         **{k:int((v & mask).sum()) for k,v in vals.items()})
    return out


def aggregate(data,name,weights):
    fields = list(data[0][name])
    z = np.array([[r[name][k] for k in fields] for r in data],np.float64)
    vals = dict(zip(fields,z.T))
    tot = {k:int(sum(a)) for k,a in vals.items()}
    assert tot['new_first']==tot['retained']+tot['gained']
    assert tot['old_first']==tot['retained']+tot['lost']
    result = dict(counts=tot)
    for var,kind in MEASURES:
        b = vals['old_'+var]
        c = vals['new_'+var]
        den = vals[kind]
        assert (den>=b).all() and (den>=c).all()
        t = weights@den
        assert (t>0).all()
        stat = (weights@(c-b))*100/t
        leave_one = 100*((c-b).sum()-(c-b))/(den.sum()-den)
        result[var+'_'+kind] = dict(old=100*b.sum()/den.sum(),new=100*c.sum()/den.sum(),
            delta=100*(c-b).sum()/den.sum(),ci95=np.quantile(stat,[.025,.975]).tolist(),
            roots_with_den=int((den>0).sum()),lower_equal_higher=[int(m.sum()) for m in (c<b,c==b,c>b)],
            leave_one_out=[leave_one.min(),leave_one.max()])
    return result


def run(tag):
    assert __debug__ and tag in ('A','B')
    w = table()
    code = source(FILES)
    if tag == 'B':
        assert read(R/'fitcheck.json')['code']==code
    rows = [count(s,x,w) for s,x in roots(tag)]
    n = len(rows)
    rng = np.random.default_rng(25122613)
    weights = rng.multinomial(n,np.full(n,1/n),20000)
    stats = {k:aggregate(rows,k,weights) for k in NAMES}
    a = stats['all']
    if tag=='A':
        t = read(Q/'opportunity.json')['A']['all']['counts']
        for k,j in zip(('eligible','legal_actions','first_success','first_three','stable_exists'),
                       ('menus','options','old_first','old_three','possible'),strict=True):
            assert a['counts'][j]==t[k]
        assert a['counts']['hard']==t['pruned_miss']-t['pruned_and_none_tried']
    gates = dict(coverage=a['counts']['possible']>=1000,
                 first=a['first_possible']['delta']>=2,positive=a['first_possible']['ci95'][0]>0,
                 three=a['three_possible']['delta']>=0,
                 crowded=stats['crowded']['first_possible']['delta']>=1,
                 difficult=a['counts']['hard']>=100,reach=a['rescue_hard']['delta']>=5)
    res = dict(code=code,collection=sha(Q/'all.json'),env=env(),group=tag,counts=stats,
               checks=sum(r['reference'] for r in rows),roots=rows)
    if tag=='B':
        res.update(gates=gates,statistical_pass=bool(all(gates.values())),
                   freeze=sha(R/'fitcheck.json'))
        res['gates']={k:bool(v) for k,v in gates.items()}
    store(R/('fitcheck.json' if tag=='A' else 'heldout.json'),res)
    print(tag,'technical reference checks',res['checks'])
    print(a['counts'])
    for k,t in stats.items():
        print(k,*[round(t[key]['delta'],2) for key in
              ('first_possible','three_possible','first_menus','rescue_hard')],
              'first CI',np.round(t['first_possible']['ci95'],2))
    if tag=='B':
        print(res['gates'])


if __name__ == '__main__':
    run(sys.argv[1])

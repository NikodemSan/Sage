"""Audit the two frozen trials, then estimate the predeclared paired speed ratios."""
from build import R, LIVE, CPUS, ARMS, persist, read, sha
from timing import schedule, precheck
import json, gzip
import numpy as np

def ratios(t):
    d=np.log(t)
    rng=np.random.default_rng(26122602)
    boot=np.concatenate([np.exp(d[rng.integers(0,len(t),(500,len(t)))].mean(axis=1)) for _ in range(40)])
    lo,hi=np.quantile(boot,[.025,.975])
    return dict(geo=float(np.exp(d.mean())),lower=float(lo),upper=float(hi),
            median=float(np.median(t)),n_faster=int((t>1).sum()))

def check(v,old):
    path=R/f'timing-{v}.json.gz'
    t=json.loads(gzip.decompress(path.read_bytes()))
    assert t['version']==v and t['meta']==precheck()
    assert len(t['workers'])==3
    spec=schedule()
    peak=0
    for phase,workers in enumerate(t['workers']):
        assert len(workers)==6
        for i,w in enumerate(workers):
            h=w['header']
            assert h['lane']['cpu']==CPUS[i] and h['index']==i and h['phase']==phase
            assert h['kind']==spec[i]['order'][phase]
            assert h['versions']==read(R/f"cold-{h['kind']}-{v}.json")['environment']
            assert w['finish']>w['start']
            peak=max(peak,max(w['memory'].values()))
        assert min(w['finish'] for w in workers)>max(w['start'] for w in workers)
    assert peak<2000000000
    rows=t['rows']
    assert [r['slot'] for r in rows]==list(range(328))
    nodes=iterations=0
    for j,r in enumerate(rows):
        assert old[j]['slot']==j and r['cpu']==CPUS[j%6]
        target=old[j]['base']['result']
        for k in ARMS:
            assert r[k]['result']==target and r[k]['wall_ns']>0 and r[k]['cpu_ns']>=0
        nodes+=target['nodes']
        iterations+=len(target['iterations'])
    assert nodes==42072194 and iterations==4592
    wall={k:np.array([r[k]['wall_ns'] for r in rows],dtype=np.float64) for k in ARMS}
    scores={k:dict(nps=float(nodes*1e9/w.sum()),wall_s=float(w.sum()*1e-9),
             cpu_s=sum(r[k]['cpu_ns'] for r in rows)*1e-9) for k,w in wall.items()}
    detail={}
    for a,b in [('dense','base'),('dense','packed'),('packed','base')]:
        r=wall[b]/wall[a]
        name=a+'_over_'+b
        detail[name]=ratios(r)
        detail[name]['by_lane']=[float(np.exp(np.log(r[i::6]).mean())) for i in range(6)]
        detail[name]['aggregate']=float(wall[b].sum()/wall[a].sum())
    return dict(sha=sha(path),nodes=nodes,iterations=iterations,roots=len(rows),
                ratios=detail,scores=scores,peak_bytes=peak)

def main():
    assert __debug__
    old=read(LIVE/'timing1.json')['rows']
    a,b=[check(v,old) for v in (12,14)]
    ra,rb=[r['ratios'] for r in (a,b)]
    rules=dict(release12=ra['dense_over_base']['geo']>=.95,
               lower12=ra['dense_over_base']['lower']>.92,
               release14=rb['dense_over_base']['geo']>=.93,
               packed12=ra['dense_over_packed']['geo']>=.84,
               packed14=rb['dense_over_packed']['geo']>=.84)
    persist(R/'assessment.json',dict(py12=a,py14=b,rules=rules,passed=all(rules.values()),meta=precheck()))
    for v,r in ((12,ra),(14,rb)):
        for k,d in r.items():
            print(v,k,*[round(d[j],5) for j in ('geo','lower','upper','aggregate')])
    print(rules,all(rules.values()))

if __name__=='__main__':
    main()

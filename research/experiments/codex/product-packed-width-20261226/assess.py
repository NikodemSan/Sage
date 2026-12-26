"""Check all results and clocks before scoring the preregistered speed decision."""
from build import R, LIVE, OLD, CPUS, read, sha, verify, persist
from resource_lane import pin
import sys
import math

SEED=26122602


def report(path):
    import numpy as np
    data=read(path)
    meta=data['meta']
    assert meta['lock']==verify() and meta['previous']==OLD==sha(LIVE/'timing1.json')
    assert all(sha(R/f)==h for f,h in meta['protocol'].items())
    prior=read(LIVE/'timing1.json')['rows']
    items=data['rows']
    assert len(items)==len(prior)==328 and len(data['workers'])==6
    versions=data['workers'][0][0]['versions']
    for cpu, workers in zip(CPUS,data['workers']):
        assert [w['arm'] for w in workers]==['base','trial']
        assert all(w['versions']==versions and w['lane']['cpu']==cpu for w in workers)
    for i,(a,b) in enumerate(zip(items,prior)):
        assert i==a['slot']==b['slot'] and a['cpu']==CPUS[i%6]
        assert a['first']==('trial' if (i%6+i//6)%2 else 'base')
        assert a['base']['result']==a['trial']['result']==b['base']['result'],i
        for k in ('base','trial'):
            t=a[k]
            assert t['wall_ns']>0 and t['cpu_ns']>=0
            v=t['result']
            assert v['stats']['nodes']==v['nodes'] and len(v['iterations'])==v['depth']
    times=lambda k: np.array([[a[arm][k] for arm in ('base','trial')] for a in items],np.float64)
    wall=times('wall_ns')
    cpu=times('cpu_ns')
    nodes=sum(a['base']['result']['nodes'] for a in items)
    iters=sum(a['base']['result']['depth'] for a in items)
    log=np.log(wall[:,0]/wall[:,1])
    rng=np.random.default_rng(SEED)
    boot=np.exp(log[rng.integers(0,len(items),(20000,len(items)))].mean(axis=1))
    def ratio(x):
        return float(x[:,0].sum()/x[:,1].sum())
    def groups(key):
        out={}
        for f in sorted({r[key] for r in items}):
            mask=np.array([r[key]==f for r in items])
            out[str(f)]=dict(n=int(mask.sum()),wall_geo=float(np.exp(log[mask].mean())),
                     wall_total=ratio(wall[mask]),cpu_total=ratio(cpu[mask]))
        return out
    return dict(versions=versions, source=sha(path),pairs=len(items),iters_per_arm=iters,nodes_per_arm=nodes,
            wall_geo=float(np.exp(log.mean())),wall_interval=np.quantile(boot,[.025,.975]).tolist(),
            wall_median=float(np.median(np.exp(log))),faster=int((log>0).sum()),
            total_wall_s=(wall.sum(axis=0)/1e9).tolist(),total_cpu_s=(cpu.sum(axis=0)/1e9).tolist(),
            nps=(nodes/(wall.sum(axis=0)/1e9)).tolist(),cpu_total=ratio(cpu),wall_total=ratio(wall),
            by_lane=groups('cpu'),by_first=groups('first'),
            terminal=[r['slot'] for r in items if r['base']['result']['depth']<14])


if __name__=='__main__':
    assert __debug__
    pin(10)
    assert len(sys.argv)==1
    r=report(R/'timing-14-1.json')
    assert r['versions']['python']=='3.14.2' and r['nodes_per_arm']==42072194 and r['iters_per_arm']==4592
    good=(r['wall_geo']>=.93 and r['wall_interval'][0]>=.91 and r['wall_total']>=.91)
    persist(R/'decision.json',dict(run=r,cost_gate=good,seed=SEED,script=sha(R/'assess.py')))
    print('Cost gate only',good)
    print({k:v for k,v in r.items() if k not in ('by_lane','versions','source')})

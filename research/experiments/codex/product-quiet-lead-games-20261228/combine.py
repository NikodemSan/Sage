"""Prespecified decisions, exact paired bootstrap, descriptive splits and latencies."""
from collections import Counter,defaultdict
import math
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
import sys
import numpy as np
import prepare as p
from recount import replay

R=Path(__file__).resolve().parent


def elo(frac):
    if 0<frac<1:
        return 400*math.log10(frac/(1-frac))
    return None


def interval(totals):
    n=len(totals)
    counts=[totals.count(k) for k in range(5)]
    assert sum(counts)==n and n>0
    # Exact integer polynomial. Support is 0 to 4 half-points per pair.
    coeff=[1]
    for _ in range(n):
        a=[0]*(len(coeff)+4)
        for k,m in enumerate(counts):
            if m:
                for j,v in enumerate(coeff):
                    a[k+j]+=m*v
        coeff=a
    assert sum(coeff)==n**n
    def quantile(k):
        s=0
        threshold=k*n**n
        for i,m in enumerate(coeff):
            s+=m
            if s*40>=threshold:
                return i/(4*n)
        raise AssertionError
    lo,hi=quantile(1),quantile(39)
    rate=sum(totals)/(4*n)
    return dict(pentanomial=counts,pairs=n,score=rate,paired_95=[lo,hi],elo=elo(rate),elo_95=[elo(lo),elo(hi)])


def check_plans():
    frozen=p.read(R/'frozen.json')
    assert frozen['order']==p.sha(R/'order.json') and frozen['schedule_verified']
    starts=p.order()
    for half,label in enumerate(p.HALVES):
        base=R/label
        path=base/'evidence/plan.json'
        assert p.sha(path)==frozen['plans'][half]
        plan=p.read(path)
        assert plan['source']['main']==p.PIN and plan['half']==half and plan['import_limit_ms']==30000
        assert plan['weights']==frozen['weights'] and plan['weights']['control']==p.CONTROL
        assert plan['timing']==dict(initial_ms=10000,increment_ms=100,max_ply=600)
        assert plan['lanes']==list(p.CORES) and plan['games_planned']==300
        c,t=plan['files']['control'],plan['files']['trial']
        p.check_pins(c,t)
        assert c['weights.npz']==p.CONTROL and t['weights.npz']==plan['weights']['trial']
        assert all(p.sha((base if (base/k).is_file() else R)/k)==h for k,h in plan['harness'].items())
        allgames={g['round']:(cpu,g) for cpu in p.CORES for g in plan['schedule'][str(cpu)]}
        assert len(allgames)==300
        for s in starts[half*150:half*150+150]:
            for j in (0,1):
                cpu,g=allgames[s['round']+j]
                assert g['fen']==s['fen'] and g['opening']==s['name'] and cpu==s['cpu']
                assert g[('white','black')[j]]==s['first'] and g['arm']=='trial'
                assert {g['white'],g['black']}=={'control','trial'}
    return frozen


def stats(data,metrics):
    audit={r['fen']:r['cp'] for r in p.read(R/'opening-audit.json')['audit'] if r['selected']}
    out=defaultdict(list)
    for r in data:
        for k in ['all',f"cpu{r['cpu']}",'white' if r['white'] else 'black',
                  'favoured' if (audit[r['fen']]>0)==r['white'] else 'disadvantaged']:
            out[k].append(r['score'])
    wdl={k:[v.count(s) for s in (1,.5,0)] for k,v in out.items()}
    assert len({r['fen'] for r in data})*2==len(data)
    totals=[]
    for a,b in zip(data[::2],data[1::2],strict=True):
        assert a['fen']==b['fen'] and a['cpu']==b['cpu'] and a['white']!=b['white']
        totals.append(int(2*(a['score']+b['score'])))
    perf={}
    for arm,values in metrics.items():
        assert len(values['import_ms'])==len(data)
        perf[arm]={}
        for k,v in values.items():
            perf[arm][k]=dict(count=len(v),mean=float(np.mean(v)),total=sum(v),
                              p50_p95_p99_max=np.percentile(v,[50,95,99,100]).tolist())
    assert sum(len(x['ms']) for x in metrics.values())==sum(r['plies'] for r in data)
    ci=interval(totals)
    points=sum(totals)/2
    if len(data)==300:
        decision='finish_second_half' if points>150 else 'stop_for_cost'
    else:
        assert len(data)==600
        decision='qualifies_for_long_games' if points>=312 and ci['paired_95'][0]>.50 else 'stop_after_screen'
    return dict(games=len(data),wdl=wdl,points=points,decision=decision,**ci,performance=perf,
                ends=Counter(r['termination'] for r in data))


def main(action):
    assert action in ('first','both')
    frozen=check_plans()
    metrics={a:defaultdict(list) for a in ('control','trial')}
    data=[]
    for half in range(1 if action=='first' else 2):
        if half:
            assert result['decision']=='finish_second_half'
        data+=replay(R,half,metrics)
        result=stats(data,metrics)
        name=('first','both')[half]
        p.save(R/f'{name}-scores.json',dict(frozen=frozen,rounds=data))
        p.save(R/f'{name}-result.json',result)
        print(name,result['wdl']['all'],result['points'],result['paired_95'],result['decision'])


if __name__=='__main__':
    assert __debug__
    arg,=sys.argv[1:]
    main(arg)

"""Extra read-only screen audit for the frozen Product comparison, run after recount.py.
Print JSON. The predeclared game gate is in MATCH.md. Secondary estimates never change it.
"""
from pathlib import Path
import hashlib, json, random, sys, math
from collections import Counter,defaultdict
import numpy as np
P=Path(__file__).resolve().parent
D=P.parent
M=D/'net4-product1024-group-match'
E=M/'evidence'
A=D/'net4-product1024-match'
def j(f):return json.loads(f.read_bytes())
def sha(f):
    with f.open('rb') as fp:return hashlib.file_digest(fp,'sha256').hexdigest()
def count(xs):return [xs.count(x) for x in (1,.5,0)]
def check():
    assert __debug__
    assert j(E/'job-status.json')['status']=='verified'
    s=j(E/'SUMMARY.json')
    p=j(E/'plan.json')
    v=j(E/'launch-verification.json')
    g=j(M/'assessment/gate.json')
    assert sha(A/'evidence/plan.json')=='04557a752ea521ecfdd12ece68876c8a382713087bcfd0e29f3e571e5c9e0d7d'
    old=j(A/'evidence/plan.json')
    assert sha(E/'plan.json')==s['plan_sha256']==v['plan_sha256']
    for name in ['schedule','timing','lanes','threads','dependencies','games_planned','import_limit_ms']:
        assert p[name]==old[name]
    assert p['weights']=={'control':g['reference'],'trial':g['weights']}
    assert p['files']['control']==old['files']['trial']
    assert p['weights']['control']==old['weights']['trial']!=p['weights']['trial']
    assert g['weights']==sha(D/'net4-product1024-group/fast/run-4/epoch-4.npz')
    sizes={}
    for name,files in p['files'].items():
        root=M/'engines'/name
        assert all(sha(root/f)==h for f,h in files.items())
        sizes[name]=sum((root/f).stat().st_size for f in files)
        assert files['weights.npz']==p['weights'][name] and sizes[name]<50000000
    assert p['lanes']==[0,2,4,6,8,10] and p['threads']==1
    assert p['timing']==dict(initial_ms=10000,increment_ms=100,max_ply=600)
    assert p['import_limit_ms']==30000 and s['games']==p['games_planned']==600
    assert s['usable_as_strength_screen']
    log=(M/'recount.log').read_bytes()
    log=log.decode('utf-16' if log.startswith(b'\xff\xfe') else 'utf-8-sig')
    assert 'all 600 games verified, 300 pairs' in log and 'Independent 50k pairs bootstrap percent' in log
    pre=j(E/'preflight-host.json')
    setups,checks,metrics,signs,terms={}, {}, [], {},Counter()
    scores=defaultdict(list);eco=defaultdict(list)
    by_fen={r['fen']:r['code'] for r in j(M/'opening-audit.json')['audit'] if r['selected']}
    assert len(by_fen)==300
    for cpu in p['lanes']:
        key=str(cpu)
        vrow=v['first_move_by_cpu'][key]
        assert vrow['affinity_mask']==1<<cpu
        lane=E/f'cpu{cpu}'
        verified=j(lane/'verification.json')
        checks[key]=sha(lane/'verification.json')
        assert verified['cpu']==cpu and len(verified['games'])==100
        assert all(sha(lane/f)==h for f,h in verified['hashes'].items())
        assert set(verified['metrics'])==set(pre['imports_ms'][key])==set(p['weights'])
        for arm,m in verified['metrics'].items():
            assert m['imports']==100 and m['init_failures']==m['fallbacks']==0
            assert max(m['init_max_ms'],pre['imports_ms'][key][arm])<=30000
            metrics.append(m)
        for row,plan in zip(verified['games'],p['schedule'][key],strict=True):
            assert all(row[k]==val for k,val in plan.items())
            assert row['result'] in ('1-0','0-1','1/2-1/2')
            assert row['termination'] in ('checkmate','threefold_repetition','insufficient_material','fifty_moves','stalemate','local_ply_cap')
            terms[row['termination']]+=1
            fen=row['fen']; side=row['white']; lbl=row['opening']
            anchor=(fen,cpu)
            assert setups.setdefault(lbl,anchor)==anchor and fen in by_fen
            if lbl not in signs:signs[lbl]=set()
            assert side not in signs[lbl] and {side,row['black']}=={'control','trial'}
            signs[lbl].add(side)
            point=.5 if row['result']=='1/2-1/2' else int((side=='trial')==(row['result']=='1-0'))
            assert row['score']==point
            scores[lbl].append(point)
    assert len(scores)==len(set(v[0] for v in setups.values()))==300 and all(len(x)==2 for x in signs.values())
    assert scores==s['trial_opening_scores'] and terms==s['terminations']
    points=[x for pair in scores.values() for x in pair]
    wdl=count(points)
    assert wdl==[s['trial_wdl'].get(k,0) for k in ('win','draw','loss')]
    q=[sum(pair)/2 for pair in scores.values()]
    bins=[q.count(i/4) for i in range(5)]
    assert bins==s['pentanomial']
    mean=sum(q)/len(q)
    rng=random.Random(12122026)
    boot=sorted(sum(rng.choices(q,k=300))/300 for _ in range(20000))
    ci=[boot[500],boot[19499]]
    assert mean==s['trial_fraction'] and ci==s['paired_95_score']
    passed=mean>=.52 and ci[0]>.50
    assert passed==s['cleared_screen']
    # Secondary sensitivity to related openings. Weight each drawn family by its pair count.
    for k,pair in scores.items():eco[by_fen[setups[k][0]]].append(sum(pair)/2)
    sizeseco=np.array([len(y) for y in eco.values()])
    sums=np.array([sum(y) for y in eco.values()])
    sample=np.random.default_rng(20122026).integers(len(eco),size=(20000,len(eco)))
    sensitivity=np.quantile(sums[sample].sum(1)/sizeseco[sample].sum(1),[.025,.975])
    return dict(plan=sha(E/'plan.json'),summary=sha(E/'SUMMARY.json'),script=sha(Path(__file__)),
            checks=checks,recount=sha(M/'recount.log'),weights=p['weights'],package_bytes=sizes,
            preflight_max_ms=max(max(row.values()) for row in pre['imports_ms'].values()),
            init_max_ms=max(m['init_max_ms'] for m in metrics),imports=sum(m['imports'] for m in metrics),
            calls=sum(m['calls'] for m in metrics),fallbacks=sum(m['fallbacks'] for m in metrics),
            terms=terms,wdl=wdl,mean=mean,paired95=ci,pentanomial=bins,technical=True,passed=passed,
            families=len(eco),eco_sensitivity95=sensitivity.tolist())
if __name__=='__main__':print(json.dumps(check(),indent=1,sort_keys=True))


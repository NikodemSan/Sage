"""Analyze paired, fixed-depth search cost. One root per source game."""
import json,hashlib,sys
from pathlib import Path
import numpy as np
base=Path(__file__).resolve().parent
def rows(name):return list(map(json.loads,(base/(name+'.jsonl')).read_bytes().splitlines()))
refs=rows('pin')
assert len(refs)==24
data=json.loads((base/'../../net4-width512/Stage1/sample.json').read_bytes())['cases']
assert len({data[5*j]['game'] for j in range(24)})==24
assert all(r['fen']==data[i*5]['picks'][i%6]['fen'] and len(r['it'])==15 for i,r in enumerate(refs))
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def measure(tag):
    r=rows(tag)
    assert len(r)==438
    order=[0,3,7]
    ns=np.zeros((3,24,6))
    for row in r:
        i=row['i']
        for k in ('fen','nodes','ret','it'):assert row[k]==refs[i][k]
        if row['n']<0:continue
        pos=(order.index(row['n']),i,row['rep'])
        assert ns[pos]==0
        ns[pos]=row['ns']
    assert ns.min()>0
    t=ns.sum(axis=2)
    nodes=sum(a['nodes'] for a in refs)*6
    rng=np.random.default_rng(161226)
    samples=rng.integers(0,24,size=(20000,24))
    draws=t[:,samples].sum(axis=2)
    results={}
    for i,n in enumerate(order):
        results[n]=dict(nps=nodes*1e9/t[i].sum(),aggregate_loss_pct=100*(1-t[0].sum()/t[i].sum()),
            bootstrap95=np.quantile(100*(1-draws[0]/draws[i]),[.025,.975]).tolist(),
            by_repeat_loss_pct=(100*(1-ns[0].sum(axis=0)/ns[i].sum(axis=0))).tolist(),
            median_by_position_loss_pct=float(np.median(100*(1-t[0]/t[i]))))
    return dict(nodes_per_arm=nodes,roots=24,passes=6,matched_searches=len(r),iterations=len(r)*15,
        hashes={str(p.relative_to(base)):digest(p) for p in [base/(tag+'.jsonl'),base/'pin.jsonl',*sorted((base/tag).glob('*.py')),base/tag/'weights.npz']},
        results=results)
for tag in sys.argv[1:]:
    report=measure(tag)
    print(tag,report['nodes_per_arm'],report['results'])
    (base/(tag+'-report.json')).write_text(json.dumps(report,indent=2))

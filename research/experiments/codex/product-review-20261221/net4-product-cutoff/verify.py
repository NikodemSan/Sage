"""Separate recount with only serialized inputs. Never invokes a chess engine."""
from collections import Counter
import hashlib
import json
from pathlib import Path
import numpy as np

R=Path(__file__).resolve().parent
P=R.parent/'net4-product-search-audit'/'search.jsonl'
def read(s):
    return json.loads((R/s).read_bytes())
def lines(s):
    with (R/s).open('rb') as fp:
        return [json.loads(x) for x in fp]
def sha(p):
    with (R/p).open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()

assert __debug__
assert sha('lock.json')=='2eea3ce42e4b1771d53c818d716ae76099db3862ebbcead352d64d3f318414f3'
assert sha(P)=='62938c8d962f67ac233b6fe869c91da104f67dabddb7f56c7b244483b9de04b4'
e=read('verified.json')
for table in (e['evidence'], read('result-hashes.json')):
    for name,h in table.items():
        assert sha(name)==h, name
def normalized(a):
    assert not any(a['diagnostics'].values())
    return {k:([dict((f,it[f]) for f in it if f!='ms') for it in a[k]] if k=='iterations' else a[k])
            for k in a if k not in ('diagnostics','ns')}
allrows=lines('search.jsonl')
prev=lines(P)
marks=lines('grades.jsonl')
contrasts=read('contrasts.json')
result=read('result.json')
assert len(prev)==len(allrows)==len(contrasts)==e['rows']==720
assert len(set(a['game'] for a in allrows))==720
assert Counter(a['side'] for a in allrows)=={'w':360,'b':360}
grading={x['id']:x for x in marks}
assert len(grading)==len(marks)==e['changed']
cp=np.zeros(720,dtype=np.int64)
wdl=np.zeros_like(cp)
pc=np.zeros_like(cp)
cost=[]
short=0
for i,(old,a,q) in enumerate(zip(prev,allrows,contrasts,strict=True)):
    assert i==a['id']==q['id']
    assert all(old[k]==a[k] for k in old if k not in ('lock','control','trial'))
    assert normalized(old['control'])==normalized(a['control'])
    assert a['lock']==sha('lock.json')
    pc[i]=a['pieces']
    mm=[a[s]['move'] for s in ('control','trial')]
    dur=[a[s]['ns']/a[s]['nodes'] for s in ('control','trial')]
    cost.append(dur[1]/dur[0])
    assert abs(cost[-1]-q['per_node_ratio'])<1e-12
    assert (mm[0]!=mm[1])==(i in grading)==q['change']
    if i in grading:
        g=grading[i]
        assert g['fen']==a['fen'] and g['lock']==a['lock'] and sorted(g['grades'])==sorted(mm)
        for sign,m in zip((-1,1),mm):
            raw=g['grades'][m]
            last=raw['trace'][-1]
            if raw['max_nodes']<800000:
                assert last['mate'] is not None or last['depth']>=245
                short+=1
            assert last['pv'][0]==m and sum(last['wdl'])==1000
            cp[i]+=sign*int(np.clip(last['cp'],-300,300))
            wdl[i]+=sign*(last['wdl'][0]-last['wdl'][2])
    assert q['delta']==cp[i] and q['wdl2']==wdl[i]
rng=np.random.default_rng(19122641)
boot=np.concatenate([cp[rng.integers(720,size=(500,720),dtype=np.int32)].mean(axis=1) for _ in range(40)])
ci=np.quantile(boot,[.025,.975])
assert np.allclose(ci,result['confidence']['cp'],atol=1e-12,rtol=0)
halves=[float(cp[(np.arange(720)//6)%2==h].mean()) for h in (0,1)]
crowded=float(cp[pc>=22].mean())
expected=float(wdl.sum()/(720*2000))
gains=int((cp>=40).sum())
losses=int((cp<=-40).sum())
checks=[cp.sum()>=360,ci[0]>0,wdl.sum()>0,min(halves)>=0,crowded>=0,gains>losses,np.median(cost)<=1.03]
assert all(checks)==result['passed']
assert len(grading)==result['panel']['moves_changed']
for k,x in [('mean_cp',cp.mean()),('mean_expected_score',expected),('gains40',gains),('losses40',losses),('median_per_node_ratio',np.median(cost))]:
    assert abs(result['panel'][k]-x)<=1e-12
o=dict(input_sha=sha('result.json'),prior_control_sha=sha(P),controls_matched=len(prev),
       changed=len(grading),lines=2*len(grading),early_terminations=short,cp_total=int(cp.sum()),mean=float(cp.mean()),
       interval=ci.tolist(),wdl2_total=int(wdl.sum()),expected=expected,gains=gains,losses=losses,
       halves=halves,crowded=crowded,median_ratio=float(np.median(cost)),
       extreme=[(int(i),int(cp[i]),int(wdl[i])) for i in (cp.argmax(),cp.argmin())],
       net_excluding_largest_gain=int(cp.sum()-cp.max()),passed=all(checks))
out=R/'recount.json'
if out.exists():
    assert read(out)==json.loads(json.dumps(o))
else:
    with out.open('x',encoding='utf-8',newline='\n') as f:
        json.dump(o,f,indent=2)
        f.write('\n')
print(o)

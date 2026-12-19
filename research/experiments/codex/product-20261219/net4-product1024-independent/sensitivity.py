"""Supplementary checks of the enrolled pairs. Run after recount and profile."""
import json,math,hashlib
from collections import Counter
from pathlib import Path
R=Path(__file__).resolve().parent
def read(k):return json.loads((R/k).read_bytes())
def sha(k):return hashlib.sha256((R/k).read_bytes()).hexdigest()
p=read('evidence/plan.json');s=read('evidence/SUMMARY.json')
assert sha('evidence/plan.json')==s['plan_sha256']=='a1329144f0ffac163f0d1aa91f7d60b99172b461c352f046c926ad3c6d4ba575'
pairs=read('pairs.json')
assert len(pairs)==len({r['fen'] for r in pairs})==180
def calc(xx):
    bins=Counter(round(4*r['pair_mean']) for r in xx)
    assert bins[0]==bins[4]==0
    n=bins[1]+bins[3]
    p=min(1.,2*sum(math.comb(n,i) for i in range(min(bins[1],bins[3])+1))/2**n)
    sc=sum(x['pair_mean'] for x in xx)/len(xx)
    return dict(pairs=len(xx),bins=[bins[i] for i in range(5)],score=sc,elo=400*math.log10(sc/(1-sc)),sign_2s=p)
z=dict(primary=calc(pairs))
assert z['primary']['bins']==s['pentanomial'] and z['primary']['score']==s['trial_fraction']
# At 21:22:41 only lanes 4 and 10 were still active, at 57/60 each. Low-priority
# checks of training files on free physical cores started at 21:23:17.
for k,suffix in [('last_four',4),('entire_affected_lanes',60)]:
    omit={x['fen'] for lane in ('4','10') for x in p['schedule'][lane][-suffix:]}
    z[k]=calc([r for r in pairs if r['fen'] not in omit])
    z[k]['excluded_pairs']=sorted(x['common'] for x in pairs if x['fen'] in omit)
z['inputs']={f:sha(f) for f in ('sensitivity.py','pairs.json','evidence/SUMMARY.json','evidence/plan.json')}
with (R/'sensitivity.json').open('x') as out:json.dump(z,out,indent=1)
for k,v in z.items():
    if 'pairs' in v:print(k,{n:u for n,u in v.items() if n!='excluded_pairs'})


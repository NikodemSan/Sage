"""Separate recount from original round tables, without reusing the join logic."""
import json, statistics, csv,hashlib
from pathlib import Path
R=Path(__file__).resolve().parent
D=R.parent
load=lambda p:json.loads(p.read_bytes())
g=load(D/'net4-product-decisions/games.json')
s=load(R/'summary.json')
data=load(R/'recognition.json')
assert hashlib.sha256((R/'recognition.json').read_bytes()).hexdigest()=='753a067105914477545565df0570c6893da63779815003a2c76943e1f8f2e1cf'
source={(x['round'],x['decision']['ply']):x for x in load(D/'net4-product-decisions/decisions.json') if 'second' in x}
keys={(x['game'],x['ply']):x for x in data}
assert keys.keys()==source.keys() and len(keys)==len(data)==683
clip=lambda v:max(-300,min(v,300)) if v!=None else None
for ix,x in keys.items():
    h=g[ix[0]-1]['timeline']
    j,=[p for p,r in enumerate(h) if r['ply']==ix[1]]
    assert h[j]['arm']=='trial' and h[j]['move']==x['actualLine'][0]
    line=source[ix]['second']['played']['pv']
    assert x['actualLine']==[r['move'] for r in h[j:j+9]]
    assert x['teacherLine']==line
    n=0
    for a,b in zip(h[j:],line):
        if b!=a['move']:break
        n+=1
    assert n==x['common'] and x['matched']==(n>=2)
    for k in (1,2,4):
        z=h[j+2*k] if j+2*k<len(h) else None
        v=clip(z['score_cp']) if z else None
        assert x['d'+str(k)]==(None if v==None else v-clip(h[j]['score_cp']))
with (D/'net4-product-paths/last-pass.tsv').open() as f:
    cases=list(csv.DictReader(f,delimiter='\t'))
hist=[r for r in cases if r['group']=='persistent' and int(r['pieces'])>20 and float(r['score'])<1]
assert len(hist)==30
d={}
for r in hist:
    h=g[int(r['game'])-1]['timeline']
    i,=[p for p,t in enumerate(h) if t['ply']==int(r['ply'])]
    if i+2>=len(h) or h[i+1]['move']!=r['played_reply']:continue
    k='predicted' if r['played_best']==h[i+1]['move'] else 'unexpected'
    d.setdefault(k,[]).append(clip(h[i+2]['score_cp'])-clip(h[i]['score_cp']))
for k,x in d.items():
    a=s['hit_match_'+k]['d1']
    assert a['n']==len(x) and a['median']==statistics.median(x) and a['drop20']==sum(t<=-20 for t in x)
print('Verified all',len(keys),'rows and',d)
for k in ['crowded_nonwins_other','all_flags_match','all_flags_other','all_controls_match','crowded_controls_match','control_match','persistent_match','hit']:
    a=s[k]
    print(k,a['n'],[(a[j]['n'],a[j]['median'],a[j]['drop20']) for j in ['d1','d2','d4']],a['common4'])

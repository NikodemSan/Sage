"""Descriptive performance and opening-block breakdown of a completed equal-clock match."""
from pathlib import Path
import sys,json,hashlib,math,statistics,collections,random
D=Path(sys.argv[1]).resolve()
E=D/'evidence'
J=lambda p:json.loads(p.read_bytes())
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
P=J(E/'plan.json')
S=J(E/'SUMMARY.json')
assert S['plan_sha256']==sha(E/'plan.json') and S['usable_as_strength_screen']
T=[t for t in P['weights'] if t!='control']
assert len(T)==1
t=T[0]
provenance={'plan':S['plan_sha256'],'summary':sha(E/'SUMMARY.json'),'script':sha(Path(__file__))}
cp={r['fen']:r['cp'] for r in J(D/'opening-audit.json')['audit'] if r['selected']}
games={}
calls=collections.defaultdict(list)
opens=collections.defaultdict(dict)
for k in P['lanes']:
    lane=E/f'cpu{k}'
    p=lane/'match.jsonl'
    ver=J(lane/'verification.json')
    assert sha(p)==ver['hashes']['match.jsonl']==next(l['hashes']['match.jsonl'] for l in S['lanes'] if l['cpu']==k)
    pend={}
    for g in ver['games']:
        i=g['round']
        assert i not in games
        games[i]=g
        pend[i]=[]
        opens[g['fen']][g['white']]=i
    with p.open() as f:
        for line in f:
            r=json.loads(line)
            if r['event']!='move' or r['failure']:continue
            j=r['pair']
            assert games[j][r['side']]==r['engine']
            res=r['response']
            d=dict(arm=r['engine'],move=res['move'],nodes=res['nodes'] or 0,depth=res['depth'] or 0,
                t=r['elapsed_ms'],score=res['score_cp'],ply=r['ply'],before=r['before_ms'],after=r['after_ms'],fen=r['request']['fen'])
            pend[j].append(d)
            calls[d['arm']].append(d)
    for j,ps in pend.items():
        assert ps and ps[0]['ply']==16 and ps[0]['fen']==games[j]['fen']
        games[j]['moves']=ps
assert len(games)==S['games']==len(opens)*2 and set(opens)==set(cp)
def profile(g):
    real=[r for r in g if r['nodes']>0]
    if not real:return None
    cost=sum(r['t'] for r in real)
    count=sum(r['nodes'] for r in real)
    return dict(all=len(g),searched=len(real),nodes=count,elapsed_ms=cost,nps=count*1000/cost,
                mean_nodes=count/len(real),mean_depth=statistics.mean(r['depth'] for r in real),
                mean_ms=cost/len(real),p99_ms=sorted(r['t'] for r in real)[int(len(real)*.99)],
                min_before_ms=min(r['before'] for r in real))
def result(xs):
    return dict(n=len(xs),wdl=[xs.count(k) for k in (1,.5,0)],score=statistics.mean(xs)) if xs else None
out={'hash':provenance,'trial_label':t,'metrics':{},'strata':{}}
for phase,begin,end in [('all',16,601),('first_10',16,36),('next_10',36,56),('following_20',56,96),('late',96,601)]:
    out['metrics'][phase]={a:profile([r for r in calls[a] if begin<=r['ply']<end]) for a in ('control',t)}
first={a:[games[arm[a]]['moves'][0] for arm in opens.values()] for a in ('control',t)}
out['metrics']['identical_start']={a:profile(first[a]) for a in first}
x=first['control']
y=first[t]
out['initial_move']={'same':sum(a['move']==b['move'] for a,b in zip(x,y)),
    'same_depth':sum(a['depth']==b['depth'] for a,b in zip(x,y)),'higher_depth':sum(a['depth']<b['depth'] for a,b in zip(x,y)),
    'lower_depth':sum(a['depth']>b['depth'] for a,b in zip(x,y))}
delta=[]
rows=[]
for f,arm in opens.items():
    a=games[arm[t]]
    b=games[arm['control']]
    assert a['black']==b['white'] and a['white']==b['black']
    shared=0
    for r,s in zip(a['moves'],b['moves']):
        assert r['fen']==s['fen']
        if r['move']!=s['move']:break
        shared+=1
    score=(a['score']+b['score'])/2
    rows.append(dict(fen=f,cp=cp[f],pair_mean=score,prefix_plies=shared,common=a['opening'],
                     white=a['score'],black=b['score'],favoured=a['score'] if cp[f]>0 else b['score'] if cp[f]<0 else None,
                     disadvantaged=b['score'] if cp[f]>0 else a['score'] if cp[f]<0 else None))
assert statistics.mean(r['pair_mean'] for r in rows)==S[t+'_fraction']
for selector in ['favoured','disadvantaged','white','black']:
    out['strata'][selector]=result([r[selector] for r in rows if r[selector] is not None])
for lo,hi in [(0,15),(16,35),(50,80),(81,110),(111,135)]:
    out['strata'][f'opening_abs_cp_{lo}_to_{hi}']=result([r[c] for r in rows if lo<=abs(r['cp'])<=hi for c in ('white','black')])
out['prefix_median']=statistics.median(r['prefix_plies'] for r in rows)
out['opening_pair_sd']=statistics.stdev(r['pair_mean'] for r in rows)
for phase,d in out['metrics'].items():
    if d['control'] and d[t]:
        print(phase,'NPS%',round(100*(d[t]['nps']/d['control']['nps']-1),3),'ply change',round(d[t]['mean_depth']-d['control']['mean_depth'],3))
print(out['initial_move'],'pair sd',out['opening_pair_sd'],'prefix median',out['prefix_median'])
print('favoured / disadvantaged',out['strata']['favoured'],out['strata']['disadvantaged'])
with (D/'profile.json').open('x',encoding='utf8') as w:json.dump(out,w,indent=2)
with (D/'pairs.json').open('x',encoding='utf8') as w:json.dump(rows,w,indent=1)


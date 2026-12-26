"""Prepare and validate one fixed competition-clock match. This command never starts a game."""
from collections import Counter
import hashlib
import json
from pathlib import Path
import random
import shutil
import subprocess
import sys
import chess

R=Path(__file__).resolve().parent
D=R.parent
FIT=D/'net4-product-integer'
MAIN=D/'sage-main-product'
PROVENANCE='7f42f493f574c84a15066cab4307e7aff2867e7a08e540f83d08bf471331dc63'
CONTROL='b79b436f52db150db3ebed71172d80c88e9c16dee2babf6f78708534df212bd2'
PIN='f2d6dcae460be3047e4a1b96d6ddf2e575b484b0'
OPENINGS='0af32225643fb4e02ff99c8ba73724c0a43faef024362558d02dcadb7cff7d09'
AUDIT='9343b9aed00ab0be210e74d8ebc08c4598feb1008feb7962a1041e1f2491755e'
PROTOCOL='d693a4f9d35ddc53fa6edd5160b995ae60d217f0305cd018b4c6ef4a95393d88'
QUALIFICATION='d7602aee3a74326be685b28288924c3ab29aaec9b32162467ce366d1c64cd764'
SEED=26122603
FILES=('prepare.py','runner.py','referee.py','launch_check.py','MATCH.md','openings.py',
       'opening-audit.json','order.json','qualification.json','recount.py','combine.py','session.py')
CORES=(0,2,4,6,8,10)
HALVES=['match']


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def read(p):
    return json.loads(p.read_bytes())


def save(p,obj):
    raw=(json.dumps(obj,indent=2,sort_keys=True,allow_nan=False)+'\n').encode()
    if p.exists():
        assert p.read_bytes()==raw
    else:
        with p.open('xb') as f:
            f.write(raw)


def qualify():
    assert sha(R/'qualification.json')==QUALIFICATION
    result=read(R/'qualification.json')
    assert result['games']==600 and result['pairs']==300
    assert result['points']>=312 and result['paired_95'][0]>.50
    assert result['decision']=='qualifies_for_long_games'


def order():
    qualify()
    assert sha(R/'openings.py')==OPENINGS and sha(R/'opening-audit.json')==AUDIT
    from openings import LINES
    prefix={x['fen']:x['san'] for x in read(R/'opening-audit.json')['audit'] if x['selected']}
    assert len(LINES)==len(prefix)==len(set(k for k,v in LINES))==180
    selected=[r for r in read(R/'opening-audit.json')['audit'] if r['selected']]
    assert len(selected)==180 and max(Counter(r['code'] for r in selected).values())<=3
    assert all(abs(r['cp'])<=35 for r in selected)
    ids=list(range(len(LINES)))
    random.Random(SEED).shuffle(ids)
    shuffled=list(LINES)
    random.Random(SEED).shuffle(shuffled)
    assert [LINES[i] for i in ids]==shuffled
    schedule=[]
    seen=set()
    for j,i in enumerate(ids):
        name,s=LINES[i]
        board=chess.Board()
        for m in s.split():
            board.push_san(m)
        fen=board.fen()
        assert fen not in seen and prefix[fen]==s and board.ply()==16 and board.turn
        lane=CORES[j%6]
        first='trial' if (j//6+j%6)%2==0 else 'control'
        seen.add(fen)
        schedule.append(dict(index=i,name=name,fen=fen,half=0,cpu=lane,first=first,round=j*2+1))
    assert seen==set(prefix)
    for cpu in CORES:
        s=[r for r in schedule if r['cpu']==cpu]
        assert len(s)==30 and sum(x['first']=='trial' for x in s)==15
        assert all(a['first']!=b['first'] for a,b in zip(s,s[1:]))
    save(R/'order.json',dict(openings=OPENINGS,audit=AUDIT,seed=SEED,indices=ids,starts=schedule))
    return schedule


def crosscheck(root):
    starts=order()
    rounds={}
    plans=[]
    weights=files=None
    for i,half in enumerate(HALVES):
        base=root/half
        plan=read(base/'evidence/plan.json')
        assert plan['source']['main']==PIN and plan['half']==i
        assert plan['lanes']==list(CORES) and plan['games_planned']==360 and plan['openings_count']==180
        assert plan['timing']==dict(initial_ms=120000,increment_ms=500,max_ply=600)
        assert plan['threads']==1 and plan['import_limit_ms']==30000
        assert weights in (None,plan['weights']) and files in (None,plan['files'])
        files=plan['files']
        weights=plan['weights']
        assert weights['control']==CONTROL and weights['control']==weights['trial']
        check_pins(files['control'],files['trial'])
        assert all(sha(base/k)==h for k,h in plan['harness'].items())
        assert all(sha(base/n)==sha(R/n) for n in FILES)
        for lane in CORES:
            games=plan['schedule'][str(lane)]
            assert len(games)==60
            for g in games:
                assert g['round'] not in rounds
                rounds[g['round']]=(lane,g)
        plans.append(sha(base/'evidence/plan.json'))
    assert set(rounds)==set(range(1,361))
    for r in starts:
        for j in range(2):
            lane,g=rounds[r['round']+j]
            assert g['opening']==r['name'] and g['fen']==r['fen'] and lane==r['cpu']
            assert {g['white'],g['black']}=={'control','trial'} and g['arm']=='trial'
            assert g[['white','black'][j]]==r['first']
    return dict(plans=plans,weights=weights,order=sha(R/'order.json'),schedule_verified=True)


CHANGED=['zengine.py','zeval.py','zpaired.py','zsearch.py']


def check_pins(c,t):
    assert len(c)==77 and len(t)==78 and set(t)-set(c)=={'zpaired.py'}
    assert not set(c)-set(t) and sorted(f for f in t if c.get(f)!=t[f])==CHANGED
    assert t['weights.npz']==c['weights.npz']==CONTROL


def build():
    root=R
    s=order()
    assert not any((root/h).exists() for h in HALVES)
    assert sha(MAIN/'provenance.json')==PROVENANCE and sha(FIT/'decision.json')==PROTOCOL
    c=read(MAIN/'provenance.json')['file_sha256']
    assert all(sha(MAIN/n)==h for n,h in c.items())
    src=read(FIT/'inputs.json')
    assert all(c[k]==h for k,h in src['engines']['base'].items()) and src['source']==PIN
    t={**c, **src['engines']['trial']}
    check_pins(c,t)
    assert all(sha(FIT/'trial'/k)==t[k] for k in CHANGED)
    check=read(FIT/'decision.json')
    assert check['match_gate'] and check['runs']['14']['wall_geo']>=1.10
    assert check['runs']['14']['wall_interval'][0]>1.06 and check['runs']['12']['wall_geo']>1.
    for v in ('12','14'):
        assert check['runs'][v]['source']==sha(FIT/f'timing-{v}-1.json')
        assert read(FIT/f'cold-trial-{v}.json')['files']==t
        assert read(FIT/f'cold-base-{v}.json')['files']==c
    checks={n:sha(FIT/n) for n in ('inputs.json','decision.json','timing-14-1.json','timing-12-1.json',
            'cold-trial-12.json','cold-trial-14.json','cold-base-12.json','cold-base-14.json',
            'build.py','zpaired.py','assess.py','PLAN.md')}
    pins={'control':c,'trial':t}
    arms={k:dict(network=v['weights.npz'],occupancy=True,shape=[6145,1024]) for k,v in pins.items()}
    for i,name in enumerate(HALVES):
        dst=root/name
        dst.mkdir()
        for k in FILES:
            shutil.copyfile(R/k,dst/k)
        save(dst/'pins.json',pins)
        save(dst/'spec.json',dict(question='Can packed Product score at least 52% with its paired lower endpoint above 50% against Product T13 at 120+0.5?',
             arms=arms,half=i,indices=[x['index'] for x in s if x['half']==i],seed=SEED,
             checks=checks,source_manifest=PROVENANCE,source=PIN,changed=CHANGED,dry=False))
        subprocess.run([sys.executable,'-B','runner.py','freeze','engines','evidence'],cwd=dst,check=True)
    result=crosscheck(root)
    save(root/'frozen.json',result)
    print(result)


if __name__=='__main__':
    assert __debug__ and sys.version_info[:3]==(3,14,2)
    action,=sys.argv[1:]
    if action=='order':
        print('Scheduled',len(order()),'pairs',sha(R/'order.json'))
    elif action=='freeze':
        build()
    elif action=='verify':
        assert read(R/'frozen.json')==crosscheck(R)
        print('One fixed plan verified')
    else:
        raise ValueError(action)

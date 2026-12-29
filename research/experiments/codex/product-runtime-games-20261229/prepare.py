"""Prepare and validate one fixed competition-clock match. This command never starts a game."""
from collections import Counter
import hashlib
import json
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
import random
import shutil
import subprocess
import sys
import chess

R=Path(__file__).resolve().parent
D=R.parent
FIT=D/'net4-product-runtime'
MAIN=D/'sage-main-product'
PROVENANCE='7f42f493f574c84a15066cab4307e7aff2867e7a08e540f83d08bf471331dc63'
CONTROL='b79b436f52db150db3ebed71172d80c88e9c16dee2babf6f78708534df212bd2'
PIN='023cdee3e20a1d7af3aa1855372ea0f28f8f5337'
OPENINGS='54279e99cb6809fb424b261da8afafbd56e94cbd178c85928bcaf59a7e0e90e3'
AUDIT='0c89f6c1c859cc8b1e7b7f81ebe1323fe01f4b55cafdb9e7a4ae7a7ac2f4369f'
PROTOCOL={'build.py': '021cf77cd0846e97a28e2aca331820a4c5a56c9bd59a07e49a38a89fc9da55d6', 'frame.py': 'f30a457f9214a344d9b2f28dacca037176e14cd8b1bcf3684cb3dda07328443a', 'cold.py': 'e51cca550ab1a1e6264ee42c1f423b31225ce9dc0dec1056003a57b98f5450f0', 'inputs.json': '2e1b44d70340dc4177144308aaf2e80abd22045ef539d3fa223b7c77121689b8', 'cold-trial-12.json': 'c0ee1ceb3853b765e9efc2f2d7b6368863ebbe8c5bbdd9432225f88332ab88ed', 'combined.json': '913aca8fc50ecc63b2962f4b87fba25cbd252e8994d951c0b02f6bf6457c5904'}
TRIAL='b79b436f52db150db3ebed71172d80c88e9c16dee2babf6f78708534df212bd2'
QUALIFICATION='913aca8fc50ecc63b2962f4b87fba25cbd252e8994d951c0b02f6bf6457c5904'
SEED=28122666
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
    assert result['eligible'] is True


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
        assert weights['control']==CONTROL and weights['trial']==TRIAL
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


CHANGED=['zengine.py', 'zeval.py', 'zpaired.py', 'zsearch.py']


def check_pins(c,t):
    assert len(c)==77 and sorted(set(t)-set(c))==['zpaired.py']
    assert not set(c)-set(t) and sorted(f for f in t if c.get(f)!=t[f])==CHANGED
    assert t['weights.npz']==TRIAL and c['weights.npz']==CONTROL


def build():
    root=R
    s=order()
    assert not any((root/h).exists() for h in HALVES)
    assert sha(MAIN/'provenance.json')==PROVENANCE
    c=read(MAIN/'provenance.json')['file_sha256']
    assert all(sha(MAIN/n)==h for n,h in c.items())
    checks=PROTOCOL
    assert all(sha(FIT/n)==h for n,h in checks.items())
    t=read(FIT/'cold-trial-12.json')['files']
    check_pins(c,t)
    assert all(sha(FIT/'staging/cold-trial-12'/n)==h for n,h in t.items())
    pins={'control':c,'trial':t}
    arms={k:dict(network=v['weights.npz'],occupancy=True,shape=[6145,1024]) for k,v in pins.items()}
    for i,name in enumerate(HALVES):
        dst=root/name
        dst.mkdir()
        for k in FILES:
            shutil.copyfile(R/k,dst/k)
        save(dst/'pins.json',pins)
        save(dst/'spec.json',dict(question='Does compact search with Packed beat T13 by at least 183/360 points with paired randomization p <= 0.025?',
             arms=arms,half=i,indices=[x['index'] for x in s if x['half']==i],seed=SEED,
             checks=checks,source_manifest=PROVENANCE,source=PIN,changed=CHANGED,dry=False))
        subprocess.run([sys.executable,'-B','runner.py','freeze','engines','evidence'],cwd=dst,check=True)
    result=crosscheck(root)
    save(root/'frozen.json',result)
    print(result)


if __name__=='__main__':
    assert __debug__ and sys.version_info[:3]==(3,12,10)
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

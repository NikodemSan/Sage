"""Prepare and validate both halves. This command never starts a game."""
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
FIT=D/'net4-product-piece-correction'
MAIN=D/'sage-main-product'
KIND='product'
PROVENANCE='28e9f7b3d69f514936132c365dfbe661017e97289f5a5c59cf1aee634eef878e'
CONTROL='b79b436f52db150db3ebed71172d80c88e9c16dee2babf6f78708534df212bd2'
PIN='023cdee3e20a1d7af3aa1855372ea0f28f8f5337'
OPENINGS='a82c45c2e9a6dba4534c0bd2ecd919e78bd48eb9629b00de9603baff0ef15d32'
AUDIT='896dd52dae6f74d30fc35d48907cd4bddacbba8b8894bb2852f8b8288faeaeea'
PROTOCOL='7004f39eb9109fef2376393ff49e5ed68571d5bf94f83c1d9421c5e9d731dd77'
TRIAL=CONTROL
SEED=21122631
FILES=('prepare.py','runner.py','referee.py','launch_check.py','MATCH.md','openings.py',
       'opening-audit.json','order.json','recount.py','combine.py','session.py')
CORES=(0,2,4,6,8,10)
HALVES=['first','second']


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


def order():
    assert sha(R/'openings.py')==OPENINGS and sha(R/'opening-audit.json')==AUDIT
    from openings import LINES
    prefix={x['fen']:x['san'] for x in read(R/'opening-audit.json')['audit'] if x['selected']}
    assert len(LINES)==len(prefix)==len(set(k for k,v in LINES))==300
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
        schedule.append(dict(index=i,name=name,fen=fen,half=j//150,cpu=lane,first=first,round=j*2+1))
    assert seen==set(prefix)
    for cpu in CORES:
        s=[r for r in schedule if r['cpu']==cpu]
        assert len(s)==50 and sum(x['first']=='trial' for x in s)==25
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
        assert plan['lanes']==list(CORES) and plan['games_planned']==300 and plan['openings_count']==150
        assert plan['timing']==dict(initial_ms=10000,increment_ms=100,max_ply=600)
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
            assert len(games)==50
            for g in games:
                assert g['round'] not in rounds
                rounds[g['round']]=(lane,g)
        plans.append(sha(base/'evidence/plan.json'))
    assert set(rounds)==set(range(1,601))
    for r in starts:
        for j in range(2):
            lane,g=rounds[r['round']+j]
            assert g['opening']==r['name'] and g['fen']==r['fen'] and lane==r['cpu']
            assert {g['white'],g['black']}=={'control','trial'} and g['arm']=='trial'
            assert g[['white','black'][j]]==r['first']
    return dict(plans=plans,weights=weights,order=sha(R/'order.json'),schedule_verified=True)


CHANGED=['zboard.py', 'zengine.py', 'zsearch.py']


def check_pins(c,t):
    assert len(c)==len(t)==77
    assert not set(c)-set(t) and sorted(f for f in t if c.get(f)!=t[f])==CHANGED
    assert t['weights.npz']==TRIAL and c['weights.npz']==CONTROL


def build():
    root=R
    s=order()
    assert not any((root/h).exists() for h in HALVES)
    assert sha(FIT/(KIND+'.json'))==PROVENANCE and sha(FIT/('check-'+KIND+'.json'))==PROTOCOL
    models=read(FIT/(KIND+'.json'))
    check=read(FIT/('check-'+KIND+'.json'))
    assert check['passed'] and check['spec']==PROVENANCE and models['source']==KIND
    c,t=models['control'],models['trial']
    check_pins(c,t)
    assert all(sha(MAIN/n)==h and sha(FIT/KIND/n)==t[n] for n,h in c.items())
    checks={KIND+'.json':PROVENANCE,'check-'+KIND+'.json':PROTOCOL,**models['scripts']}
    assert all(sha(FIT/n)==h for n,h in checks.items())
    pins={'control':c,'trial':t}
    arms={k:dict(network=v['weights.npz'],occupancy=True,shape=[6145,1024]) for k,v in pins.items()}
    for i,name in enumerate(HALVES):
        dst=root/name
        dst.mkdir()
        for k in FILES:
            shutil.copyfile(R/k,dst/k)
        save(dst/'pins.json',pins)
        save(dst/'spec.json',dict(question='Do independent non-pawn residual corrections improve playing strength at equal clock?',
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
        print('Two plans verified')
    else:
        raise ValueError(action)

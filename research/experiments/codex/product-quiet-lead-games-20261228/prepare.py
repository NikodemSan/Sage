"""Prepare and validate both halves. This command never starts a game."""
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
FIT=D/'net4-product-quiet-lead'
MAIN=D/'sage-main-product'
PROVENANCE='7f42f493f574c84a15066cab4307e7aff2867e7a08e540f83d08bf471331dc63'
CONTROL='b79b436f52db150db3ebed71172d80c88e9c16dee2babf6f78708534df212bd2'
PIN='023cdee3e20a1d7af3aa1855372ea0f28f8f5337'
OPENINGS='a82c45c2e9a6dba4534c0bd2ecd919e78bd48eb9629b00de9603baff0ef15d32'
AUDIT='896dd52dae6f74d30fc35d48907cd4bddacbba8b8894bb2852f8b8288faeaeea'
PROTOCOL={'build.py': '17dad66d9434111ac0190f54f6039f24055ba52188348b086468d4b38d1b7fc0', 'check.py': '0f3db2b73b902f402ffe8a045ae246e5761f0d4f66f9004c98c5508df0cfdcab', 'PLAN.md': 'b9d9b370b73b08ec0066923d3fafb49bd0e2c1f92ee85bed12ec92b42c00a78d', 'product.json': '444aee9c211c35c77c33c6d465f3d879333716dd2d406a0ef4e25841f8975de4', 'check-product.json': '6c33ddb2a89005e21d69147172cdc8a27d8ba1b8ed389099767bec9ac1742c25', 'coefficients.json': 'c4df32b7370b51da7154bd0db4856b1bae9cf21d44cd36ef02c78c2972e20d70', 'diagnostic.json': 'd01b0ad80d5a946f327e666af96ce1bde5696c891dffc7ab11bd3f42ba55acb6'}
TRIAL='b79b436f52db150db3ebed71172d80c88e9c16dee2babf6f78708534df212bd2'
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


CHANGED=['zsearch.py']


def check_pins(c,t):
    assert len(c)==77 and sorted(set(t)-set(c))==[]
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
    t=read(FIT/'product.json')['trial']
    check_pins(c,t)
    assert all(sha(FIT/'product'/n)==h for n,h in t.items())
    pins={'control':c,'trial':t}
    arms={k:dict(network=v['weights.npz'],occupancy=True,shape=[6145,1024]) for k,v in pins.items()}
    for i,name in enumerate(HALVES):
        dst=root/name
        dst.mkdir()
        for k in FILES:
            shutil.copyfile(R/k,dst/k)
        save(dst/'pins.json',pins)
        save(dst/'spec.json',dict(question='Does promoting one ordinary quiet move help play without the cost of the full attack map?',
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
        print('Two plans verified')
    else:
        raise ValueError(action)

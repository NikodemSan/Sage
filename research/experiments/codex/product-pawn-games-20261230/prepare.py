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
FIT=D/'net4-product-pawn-check'
MAIN=D/'sage-ryzen-mainout'
PROVENANCE='b26634b6496a7f2b9159ed74d3bd0eea62cc13ae9cca71766cd75b2d4e553c71'
CONTROL='b79b436f52db150db3ebed71172d80c88e9c16dee2babf6f78708534df212bd2'
TRIAL='3dd599836f939410a226616c0609137882a0cec6f7ed7538c8bcc9a03e971c2a'
PIN='001005a306affdb7a8cb5e812d93733856e4b15e'
OPENINGS='6073bad3bb1a21faf1101d32ca35374f004032f8ec605c85724a713aa0ba6b34'
AUDIT='3b49fdad53d8b446814c9353f674086f7d1c89a53834bd21ff2b1842ddc1314a'
PROTOCOL={'cold-trial-12.json':'7e8afb152498581b6fcb2b4b794725c521dc18c7eb02f5a108374af7c5946be8','decision.json':'09313d1ecf2c74e920a03803320ddde2192aded6f85c057fd467632dd992fa61','cold.py':'abcf9b0eaa738374e42f679458dd9d42a663c33f8314a73fc9c3d3f16cc1a2ad','oracle-trial-12.json':'954b445aa15819c96cd45e02147955644bebcced199aaf9799399b608658671b','resource_lane.py':'ffac39669e17b401e86031655a956ccdd0af10249460c0cfaea41f4eaf028714','build.py':'3e6fba99cfc39374955a9b1de98706ce454b14ed30f07b886dc3dd995426027c','PLAN.md':'d38a2e9c19e7135eaa4d60d1929ea8e991f3e247a9c9430f97325b1ec464a237','oracle.py':'669993173056a589994f978f831adf1047f5d3222d916a8a7bd0ec9a66557bca','play.py':'a464b1a7339c2e33b243cbb8c9de141a6bbd855bbafb82a9ac125652577f7454','inputs.json':'6540b3d742bcf6c0a3a4683f9fc741055b96969a7744b7b94b1dc00ba8db6842'}
QUALIFICATION='09313d1ecf2c74e920a03803320ddde2192aded6f85c057fd467632dd992fa61'
SEED=30122612
CHOICE='trial'
QUESTION='Does the fourth pawn-coverage export against compact T13 score at least 183/360 points with paired randomization p <= 0.025?'
REPORT='Require all 360 games, at least 183 points and inclusive one-sided opening-pair randomization p <= 0.025.'
FILES=('prepare.py','runner.py','referee.py','launch_check.py','MATCH.md','openings.py',
       'opening-audit.json','order.json','qualification.json','recount.py','combine.py','session.py','checkpoints.py')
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
    assert result['eligible'] is True and result['trial']==CHOICE and result['lock']==PROTOCOL['inputs.json']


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
        assert plan['question']==QUESTION and plan['report'].endswith(REPORT)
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


CHANGED=['weights.npz', 'zboard.py', 'zengine.py', 'zeval.py', 'zpaired.py', 'zsearch.py']


def check_pins(c,t):
    assert len(c)==78 and sorted(set(t)-set(c))==[]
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
    lock=read(FIT/'inputs.json')
    assert c==lock['engines']['base']
    t=lock['engines'][CHOICE]
    check_pins(c,t)
    for k,files in [(CHOICE,t)]:
        assert read(FIT/f'cold-{k}-12.json')['files']==files
        assert all(sha(FIT/f'staging/cold-{k}-12'/n)==h for n,h in files.items())
    pins={'control':c,'trial':t}
    arms={k:dict(network=v['weights.npz'],occupancy=True,shape=[6145 if k=='control' else 18433,1024]) for k,v in pins.items()}
    for i,name in enumerate(HALVES):
        dst=root/name
        dst.mkdir()
        for k in FILES:
            shutil.copyfile(R/k,dst/k)
        save(dst/'pins.json',pins)
        save(dst/'spec.json',dict(question=QUESTION,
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

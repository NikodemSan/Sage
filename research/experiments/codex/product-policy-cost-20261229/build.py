"""Exact incumbent and quiet policy inputs. No access to match outcomes."""
from pathlib import Path
import hashlib,json,sys
R=Path(__file__).resolve().parent
D=R.parent
P=D/'net4-product-policy-search'
PRE=D/'net4-product-runtime'
LIVE=D/'net4-product-quiet-live'
OLD='0c8a5230f53fb8e3860e3a2a88b330c60bd0c31e1003b9b95af8b46c4b81a907'
HISTORIES='bad688903d9b16e97f6a2601c6accb13d03cf2454b3fa2c80f04783bcdee31dc'
SOURCES='2e1b44d70340dc4177144308aaf2e80abd22045ef539d3fa223b7c77121689b8'
W='b79b436f52db150db3ebed71172d80c88e9c16dee2babf6f78708534df212bd2'
ARMS=('base','d4','d5','d6')
CPUS=(0,2,4,6,8,10)
CODE='build.py cold.py play.py price.py compare.py timing.py report.py PLAN.md resource_lane.py'.split()
ADDITIONS='geometry.py policy.npz policy_core.py zpolicy.py'.split()

def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def read(p):
    return json.loads(p.read_bytes())

def put(p,b):
    if p.exists():
        assert p.is_file() and not p.is_symlink() and p.read_bytes()==b,p.name
    else:
        p.parent.mkdir(parents=True,exist_ok=True)
        with p.open('xb') as f:f.write(b)

def persist(p,d):
    put(p,(json.dumps(d,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode())

def build(arm):
    assert __debug__ and sys.version_info[:3]==(3,12,10)
    assert arm in ('base','trial') and sha(PRE/'inputs.json')==SOURCES
    assert sha(LIVE/'cases.json')==HISTORIES and sha(LIVE/'timing1.json')==OLD
    ref=PRE/f'cold-{arm}-12.json'
    data=read(ref)
    incumbent=data['files']
    assert data['input']==SOURCES and data['check']==['e2e4',41,10,14973]
    assert len(incumbent)==77+(arm=='trial') and incumbent['weights.npz']==W
    assert all(incumbent[n]==h for n,h in read(PRE/'inputs.json')['engines'][arm].items())
    source=PRE/'staging'/f'cold-{arm}-12'
    for n,h in incumbent.items():
        assert sha(source/n)==h and (source/n).resolve().is_relative_to(source.resolve())
    policy={n:sha(P/n) for n in ADDITIONS+['insert.py','calibrate.py','blend.json','check.json','PLAN.md']}
    audit=read(P/'check.json')
    assert audit['model']==policy['policy.npz'] and audit['inputs']==policy['blend.json']
    code=read(P/'blend.json')['code']
    for n in policy:
        if n.endswith(('.py','.md')):assert code[n]==policy[n]
    sys.path.insert(0,str(P))
    from insert import modify
    files={}
    for test in ARMS:
        target=dict(incumbent)
        if test!='base':
            blob=modify((source/'zsearch.py').read_bytes(),int(test[1:]))
            put(R/test/'zsearch.py',blob)
            target.update({n:policy[n] for n in ADDITIONS})
            target['zsearch.py']=sha(R/test/'zsearch.py')
            assert set(n for n,h in target.items() if h!=incumbent.get(n))==set(ADDITIONS+['zsearch.py'])
        files[test]=target
    lock=dict(inputs=SOURCES,arm=arm,control=sha(ref),policy=policy,engines=files,
              scripts={k:sha(R/k) for k in CODE},cases=HISTORIES,reference=OLD)
    persist(R/'inputs.json',lock)
    return verify()

def player(name):
    return R/'staging'/f'cold-{name}-12'

def materialize(name):
    lock=read(R/'inputs.json')
    ref=PRE/'staging'/('cold-'+lock['arm']+'-12')
    dst=player(name)
    assert not dst.exists() and name in ARMS
    files=lock['engines'][name]
    size=0
    for n,h in files.items():
        loc=ref
        if n in ADDITIONS:loc=P
        if name!='base' and n=='zsearch.py':loc=R/name
        assert (dst/n).resolve().is_relative_to(dst.resolve()) and sha(loc/n)==h
        put(dst/n,(loc/n).read_bytes())
        assert sha(dst/n)==h
        size+=(dst/n).stat().st_size
    assert size<50_000_000
    assert not any(f.suffix in ('.nbi','.nbc','.pyc') for f in dst.rglob('*'))
    return size,files

def verify(arms=()):
    assert __debug__ and sys.version_info[:3]==(3,12,10)
    rec=read(R/'inputs.json')
    assert rec['inputs']==SOURCES and rec['scripts']=={n:sha(R/n) for n in CODE}
    assert rec['arm'] in ('base','trial') and rec['reference']==OLD and rec['cases']==HISTORIES
    for a in arms:
        assert a in ARMS and all(sha(player(a)/n)==h for n,h in rec['engines'][a].items())
    return sha(R/'inputs.json')

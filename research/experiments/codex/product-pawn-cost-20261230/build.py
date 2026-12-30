"""Build five exact controls for the cost of pawn features, metadata order and compilation."""
from pathlib import Path
import hashlib,json,sys
R=Path(__file__).resolve().parent
D=R.parent
PRE=D/'net4-product-runtime'
LIVE=D/'net4-product-quiet-live'
OLD='0c8a5230f53fb8e3860e3a2a88b330c60bd0c31e1003b9b95af8b46c4b81a907'
HISTORIES='bad688903d9b16e97f6a2601c6accb13d03cf2454b3fa2c80f04783bcdee31dc'
SOURCES='2e1b44d70340dc4177144308aaf2e80abd22045ef539d3fa223b7c77121689b8'
W='b79b436f52db150db3ebed71172d80c88e9c16dee2babf6f78708534df212bd2'
MAIN=D/'sage-main-product'
ARMS=('base','contact','late','both','joined')
PAWN=D/'net4-product-pawn-direct'
WORK=D/'net4-product-work/mode.py'
START=D/'net4-product-startup/mode.py'
IDENTITY='f6432175b9cc9e3219378340eafca7f4e98602f110683c9552893276fdcf8da6'
VERSIONS=("5ab5704b88463150e62d763de110cf0fed781fe20645c426dec8e508195d15ff","883466c5c468b0ec1f75d48fcc23e599cb2936241bdf5538532db7a1370c21c7")
CPUS=(0,2,4,6,8,10)
CODE='build.py mode.py cold.py play.py oracle.py timing.py report.py PLAN.md resource_lane.py'.split()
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
    assert arm=='trial' and sha(PRE/'inputs.json')==SOURCES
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
    assert (sha(WORK),sha(START))==VERSIONS
    keys=read(PAWN/'inputs.json')['engines']
    assert keys['base']==incumbent
    other=keys['contact']
    assert other['weights.npz']==IDENTITY and len(other)==78 and set(other)==set(incumbent)
    assert list(sorted(n for n in other if incumbent[n]!=other[n]))==['weights.npz','zengine.py','zeval.py','zpaired.py']
    src=PAWN/'staging/cold-contact-12'
    for n,h in other.items():
        assert sha(src/n)==h
    from mode import tune
    files={'base':incumbent,'contact':other}
    for tag in ARMS[2:]:
        target=dict(other)
        for n in ('zboard.py','zsearch.py','zeval.py'):
            old=(src/n).read_bytes()
            data=tune(tag,n,old,WORK,START)
            if old!=data:
                put(R/tag/n,data)
                target[n]=sha(R/tag/n)
        assert sum(target[n]!=other[n] for n in other)==(2 if tag=='late' else 3)
        files[tag]=target
    lock=dict(inputs=SOURCES,pawn=sha(PAWN/'inputs.json'),work=sha(WORK),startup=sha(START),arm=arm,control=sha(ref),engines=files,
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
        if h!=lock['engines']['base'][n]:
            loc=PAWN/'staging/cold-contact-12' if h==lock['engines']['contact'][n] else R/name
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
    assert (sha(WORK),sha(START))==VERSIONS and rec['pawn']==sha(PAWN/'inputs.json')
    assert rec['arm']=='trial' and rec['reference']==OLD and rec['cases']==HISTORIES
    for a in arms:
        assert a in ARMS and all(sha(player(a)/n)==h for n,h in rec['engines'][a].items())
    return sha(R/'inputs.json')

if __name__=='__main__':
    sys.path.insert(0,str(R))
    print(build(sys.argv[1]))

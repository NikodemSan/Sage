"""Preserve search and agent behavior while changing Numba compilation."""
from pathlib import Path
import hashlib,json,sys
R=Path(__file__).resolve().parent
D=R.parent
PRE=D/'net4-product-policy-cost'
LIVE=D/'net4-product-quiet-live'
OLD='0c8a5230f53fb8e3860e3a2a88b330c60bd0c31e1003b9b95af8b46c4b81a907'
HISTORIES='bad688903d9b16e97f6a2601c6accb13d03cf2454b3fa2c80f04783bcdee31dc'
SOURCES='9ae7565d7210a8e0931b19725fc9c5cd868388cbd4ce0bf5d633ca898fa172c5'
W='b79b436f52db150db3ebed71172d80c88e9c16dee2babf6f78708534df212bd2'
MAIN=D/'sage-main-product'
ARMS=('base','lean','views','both')
CPUS=(0,2,4,6,8,10)
CODE='build.py mode.py cold.py play.py timing.py report.py PLAN.md resource_lane.py'.split()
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

def sample(arm):
    if arm=='base':
        assert sha(LIVE/'timing1.json')==OLD
        return [r['base']['result'] for r in read(LIVE/'timing1.json')['rows']]
    assert arm=='d6'
    report=read(PRE/'report-d6.json')
    path=PRE/'timing-base-d6.json'
    assert report['lock']==SOURCES and report['proof'][path.name]==sha(path)
    return [r[arm]['result'] for r in read(path)['rows']]

def build(arm):
    assert __debug__ and sys.version_info[:3]==(3,12,10)
    assert arm in ('base','d6') and sha(PRE/'inputs.json')==SOURCES
    assert sha(LIVE/'cases.json')==HISTORIES
    ref=PRE/f'cold-{arm}-12.json'
    data=read(ref)
    incumbent=data['files']
    assert data['input']==SOURCES and data['under_30_s']
    assert len(incumbent)==78+4*(arm=='d6') and incumbent['weights.npz']==W
    assert incumbent==read(PRE/'inputs.json')['engines'][arm]
    source=PRE/'staging'/f'cold-{arm}-12'
    for n,h in incumbent.items():
        assert sha(source/n)==h and (source/n).resolve().is_relative_to(source.resolve())
    expected=sample(arm)
    assert len(expected)==328 and sum(r['nodes'] for r in expected)==(48651012 if arm=='d6' else 42072194)
    from mode import tune
    files={'base':incumbent}
    for tag in ARMS[1:]:
        out=dict(incumbent)
        for n in ('zboard.py','zsearch.py','zeval.py'):
            b=(source/n).read_bytes()
            changed=tune(n,b,tag)
            if changed!=b:
                put(R/tag/n,changed)
                out[n]=sha(R/tag/n)
        assert sum(out[k]!=h for k,h in incumbent.items())==(1 if tag=='views' else 3)
        files[tag]=out
    lock=dict(inputs=SOURCES,arm=arm,control=sha(ref),engines=files,check=data['check'],
              scripts={k:sha(R/k) for k in CODE},cases=HISTORIES,reference=OLD)
    persist(R/'inputs.json',lock)
    return verify()

def player(name):
    return R/'staging'/f'cold-{name}-12'

def materialize(name,again=False):
    lock=read(R/'inputs.json')
    ref=PRE/'staging'/('cold-'+lock['arm']+'-12')
    dst=player(name) if not again else R/'again'/player(name).name
    assert not dst.exists() and name in ARMS
    files=lock['engines'][name]
    size=0
    for n,h in files.items():
        loc=ref
        if h!=lock['engines']['base'][n]:loc=R/name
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
    assert rec['arm'] in ('base','d6') and rec['reference']==OLD and rec['cases']==HISTORIES
    for a in arms:
        assert a in ARMS and all(sha(player(a)/n)==h for n,h in rec['engines'][a].items())
    return sha(R/'inputs.json')

if __name__=='__main__':print(build(sys.argv[1]))

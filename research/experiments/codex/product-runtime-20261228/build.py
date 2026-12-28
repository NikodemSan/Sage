"""Materialize four private players from the verified Product 1024 package."""
from pathlib import Path
import hashlib
import json

R = Path(__file__).resolve().parent
D = R.parent
MAIN = D/'sage-main-product'
LIVE = D/'net4-product-quiet-live'
SOURCE = '023cdee3e20a1d7af3aa1855372ea0f28f8f5337'
PROVENANCE = '7f42f493f574c84a15066cab4307e7aff2867e7a08e540f83d08bf471331dc63'
HEAD = 'd88f4d1a3c168557ccac988f710d129320fc6f3f1cfdce659364889db9e516b5'
HISTORIES = 'bad688903d9b16e97f6a2601c6accb13d03cf2454b3fa2c80f04783bcdee31dc'
OLD = '0c8a5230f53fb8e3860e3a2a88b330c60bd0c31e1003b9b95af8b46c4b81a907'
CPUS = (0,2,4,6,8,10)
ARMS = ('base','frame','packed','trial')


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def read(p):
    return json.loads(p.read_bytes())


def put(p, buf):
    if p.exists():
        assert p.is_file() and not p.is_symlink() and p.read_bytes()==buf, p
    else:
        p.parent.mkdir(parents=True, exist_ok=True)
        with p.open('xb') as f:
            f.write(buf)


def persist(p, obj):
    put(p, (json.dumps(obj, sort_keys=True, separators=(',',':'),allow_nan=False)+'\n').encode())


import sys
sys.path.insert(0,str(R))
P=D/'net4-product-integer'
F=D/'net4-product-frame'
ORIGINAL='e4dcc87e5dc787bbd5e2c52d9304d04ec3ffd0f439c1880d7a90c672310bea1e'
FRAME='f30a457f9214a344d9b2f28dacca037176e14cd8b1bcf3684cb3dda07328443a'
CODE=['build.py','frame.py','resource_lane.py','cold.py','play.py','oracle.py','test.py',
      'timing.py','summary.py','PLAN.md']
def build():
    assert __debug__ and sys.version_info[:3]==(3,12,10)
    assert sha(MAIN/'provenance.json')==PROVENANCE
    assert sha(P/'inputs.json')==ORIGINAL and sha(R/'frame.py')==sha(F/'frame.py')==FRAME
    assert sha(R/'resource_lane.py')==sha(P/'resource_lane.py')=='ffac39669e17b401e86031655a956ccdd0af10249460c0cfaea41f4eaf028714'
    assert sha(LIVE/'cases.json')==HISTORIES and sha(LIVE/'timing1.json')==OLD
    pins=read(MAIN/'provenance.json')['file_sha256']
    baseline={n:h for n,h in pins.items() if not n.startswith('syzygy/')}
    source=read(P/'inputs.json')['engines']
    assert len(pins)==77 and source['base']==baseline and source['trial']['zpaired.py']==HEAD
    for n,h in pins.items():assert sha(MAIN/n)==h
    from frame import transform
    engines={}
    for arm in ARMS:
        compact=arm in ('frame','trial')
        packed=arm in ('packed','trial')
        src='trial' if packed else 'base'
        files={}
        for n,h in source[src].items():
            path=P/src/n
            assert sha(path)==h
            b=path.read_bytes()
            dest=R/arm/n
            put(dest,transform(n,b,packed) if compact else b)
            files[n]=sha(dest)
        engines[arm]=files
    assert engines['frame']==read(F/'frozen.json')['players']['trial']
    assert engines['trial']['zengine.py']!=engines['frame']['zengine.py']
    for files in engines.values():
        assert files['weights.npz']==pins['weights.npz']
    persist(R/'inputs.json',dict(source=SOURCE,provenance=PROVENANCE,engines=engines,
        scripts={f:sha(R/f) for f in CODE},histories=HISTORIES,previous=OLD,packed=ORIGINAL))
    print('Four arms',verify())

def verify(arms=ARMS):
    assert __debug__ and sys.version_info[:3]==(3,12,10)
    lock=read(R/'inputs.json')
    assert lock['source']==SOURCE and lock['provenance']==PROVENANCE==sha(MAIN/'provenance.json')
    assert lock['scripts']=={f:sha(R/f) for f in CODE}
    for a in arms:
        assert a in ARMS
        for n,h in lock['engines'][a].items():assert sha(R/a/n)==h,(a,n)
    return sha(R/'inputs.json')

if __name__=='__main__':build()

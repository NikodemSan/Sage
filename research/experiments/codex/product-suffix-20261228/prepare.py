"""Rebuild the two players and bind the protocol and inputs."""
from pathlib import Path
import json,hashlib,sys
R=Path(__file__).resolve().parent
P=R.parent/'net4-product-integer'
L=R.parent/'net4-product-quiet-live'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
read=lambda p:json.loads(p.read_bytes())
def put(f,b):
    f.parent.mkdir(parents=True,exist_ok=True)
    if isinstance(b,str):b=b.encode()
    if f.suffix=='.py':compile(b,f.name,'exec')
    if f.exists():assert f.read_bytes()==b,f.name
    else:f.open('xb').write(b)
def doc(f,obj):
    put(f,json.dumps(obj,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n')


def build():
    sys.path.insert(0,str(R))
    from suffix import shorten
    assert __debug__ and sys.version_info[:3]==(3,12,10)
    assert sha(P/'inputs.json')=='e4dcc87e5dc787bbd5e2c52d9304d04ec3ffd0f439c1880d7a90c672310bea1e'
    spec=read(P/'inputs.json')
    assert sha(P/'play.py')=='6401eefadfcbd6a9d4b2cdc97ad5d582f9ff4801f691a0092b4280db1e1ad29d'
    assert sha(P/'resource_lane.py')=='ffac39669e17b401e86031655a956ccdd0af10249460c0cfaea41f4eaf028714'
    assert sha(L/'cases.json')==spec['histories'] and sha(L/'timing1.json')==spec['previous']
    variants={}
    for a in ('base','trial'):
        pins=spec['engines']['base']
        out=R/a
        for n,h in pins.items():
            path=P/'base'/n
            assert sha(path)==h
            put(out/n,shorten(path.read_text()) if n=='zsearch.py' and a=='trial' else path.read_bytes())
        variants[a]={n:sha(out/n) for n in pins}
    scripts={n:sha(R/n) for n in ['prepare.py','suffix.py','test_tails.py','bench.py','summary.py','PLAN.md']}
    doc(R/'frozen.json',dict(players=variants,source=sha(P/'inputs.json'),
        play=sha(P/'play.py'),lane=sha(P/'resource_lane.py'),histories=spec['histories'],
        timing=spec['previous'],scripts=scripts,slots=list(range(328))))
    print(sha(R/'frozen.json'))

if __name__=='__main__':build()

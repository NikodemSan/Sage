"""Materialize a three-way, equal-function test from immutable Product players."""
from pathlib import Path
import json, hashlib, os, io

R=Path(__file__).resolve().parent
D=R.parent
MAIN=D/'sage-main-product'
P=D/'net4-product-integer'
LIVE=D/'net4-product-quiet-live'
ARMS=('base','packed','dense')
CPUS=(0,2,4,6,8,10)
PIN='e4dcc87e5dc787bbd5e2c52d9304d04ec3ffd0f439c1880d7a90c672310bea1e'
HISTORIES='bad688903d9b16e97f6a2601c6accb13d03cf2454b3fa2c80f04783bcdee31dc'
OLD='0c8a5230f53fb8e3860e3a2a88b330c60bd0c31e1003b9b95af8b46c4b81a907'

def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def read(p):
    return json.loads(p.read_bytes())

def put(p,b):
    p.parent.mkdir(parents=True,exist_ok=True)
    if not p.exists():
        with p.open('xb') as f:f.write(b)
    assert p.is_file() and not p.is_symlink() and p.read_bytes()==b

def persist(p,o):
    put(p,(json.dumps(o,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode())

def change(s,a,b):
    assert s.count(a)==1,(a,s.count(a))
    return s.replace(a,b)

def transform(n,data):
    if n=='weights.npz':
        import numpy as np
        with np.load(io.BytesIO(data)) as z:weights={k:z[k] for k in z.files}
        rng=np.random.default_rng(26122603)
        proj=rng.integers(-32,33,(8,4,1024),dtype=np.int8)
        bias=rng.integers(-2048,22000,(8,4),dtype=np.int32)
        final=rng.integers(10,3001,(8,4),dtype=np.int16)
        weights.update(projection=np.concatenate([proj,proj],axis=1),
                       offset=np.concatenate([bias,bias],axis=1),
                       final=np.concatenate([final,-final],axis=1))
        buf=io.BytesIO()
        np.savez(buf,**weights)
        return buf.getvalue()
    s=data.decode()
    if n=='zeval.py':
        s=change(s,'from zpaired import paired, pack','from zdense import paired, pack, STRIDE')
        s=change(s,'offset=bucket*(h+4)','offset=bucket*STRIDE')
        s=change(s,'w2[offset:offset+h+4]','w2[offset:offset+STRIDE]')
    if n=='zengine.py':
        s=change(s,'ze.pack(self.w1, self.w2)','ze.pack(self.w1, self.w2, z["projection"], z["offset"], z["final"])')
    compile(s,n,'exec')
    return s.encode()

def build():
    assert __debug__ and sha(P/'inputs.json')==PIN
    lock=read(P/'inputs.json')
    assert sha(MAIN/'provenance.json')==lock['provenance']
    assert sha(LIVE/'cases.json')==HISTORIES and sha(LIVE/'timing1.json')==OLD
    tests=[]
    for v in (12,14):
        rec=read(R/f'kernel-{v}.json')
        assert rec['count']==12288 and rec['changed']>10000
        assert all(sha(R/n)==h for n,h in rec['hashes'].items())
        tests.append(rec['digest'])
    assert len(set(tests))==1
    engines={}
    for kind in ARMS:
        src='base' if kind=='base' else 'trial'
        pins={}
        for n,h in lock['engines'][src].items():
            p=P/src/n
            assert sha(p)==h
            data=p.read_bytes()
            put(R/kind/n,transform(n,data) if kind=='dense' else data)
            pins[n]=sha(R/kind/n)
        if kind=='dense':
            put(R/kind/'zdense.py',(R/'zdense.py').read_bytes())
            pins['zdense.py']=sha(R/'zdense.py')
        engines[kind]=pins
    files=['build.py','zdense.py','kernel.py','kernel-12.json','kernel-14.json','COST.md','resource_lane.py',
           'cold.py','play.py','timing.py','oracle.py','assess.py','schedule.json']
    persist(R/'inputs.json',dict(engines=engines,source=lock['source'],parent=PIN,histories=HISTORIES,previous=OLD,
              code={n:sha(R/n) for n in files}))
    print(verify())

def verify(arms=ARMS):
    assert __debug__
    m=read(R/'inputs.json')
    assert m['parent']==PIN and all(sha(R/n)==h for n,h in m['code'].items())
    for a in arms:
        assert a in ARMS
        assert all(sha(R/a/n)==h for n,h in m['engines'][a].items())
        assert not (R/a/'params.json').exists()
    return sha(R/'inputs.json')

if __name__=='__main__':build()

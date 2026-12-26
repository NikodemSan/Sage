"""Build a duplicate-factor timing control. Never play games with the wide clone."""
from pathlib import Path
import hashlib
import json
import os

R = Path(__file__).resolve().parent
D = R.parent
MAIN = D/'sage-main-product'
LIVE = D/'net4-product-quiet-live'
PACKED = D/'net4-product-integer'
SOURCE = 'f2d6dcae460be3047e4a1b96d6ddf2e575b484b0'
PROVENANCE = '7f42f493f574c84a15066cab4307e7aff2867e7a08e540f83d08bf471331dc63'
PARENT = 'e4dcc87e5dc787bbd5e2c52d9304d04ec3ffd0f439c1880d7a90c672310bea1e'
HISTORIES = 'bad688903d9b16e97f6a2601c6accb13d03cf2454b3fa2c80f04783bcdee31dc'
OLD = '0c8a5230f53fb8e3860e3a2a88b330c60bd0c31e1003b9b95af8b46c4b81a907'
ORACLE = '7f4b42e7cbc85894c90cf53a799d80d352bd7f2e80b3fe2fe35631ff40f43cc5'
CPUS = (0,2,4,6,8,10)
ARMS = ('base', 'trial')
SCRIPTS = ('build.py','resource_lane.py','play.py','cold.py','oracle.py','timing.py','assess.py','PLAN.md')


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
    put(p, (json.dumps(obj,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode())


def clone(source,target):
    os.environ['OPENBLAS_NUM_THREADS']='1'
    import numpy as np
    with np.load(source,allow_pickle=False) as z:
        d={k:z[k] for k in z.files}
    for k in ('w1','b1'):
        a,b=np.split(d[k],2,axis=-1)
        d[k]=np.concatenate((a,a,b,b),axis=-1)
    old=d['w2'].reshape(8,1025)
    u,v=np.split(old[:,:-1].astype(np.int64),2,axis=1)
    w=np.hstack((u//2,u-u//2,v//2,v-v//2,old[:,[-1]])).astype(old.dtype)
    assert np.array_equal(w[:,:-1].reshape(8,2,2,512).sum(axis=2).reshape(8,-1),old[:,:-1])
    assert np.array_equal(w[:,-1],old[:,-1])
    d['w2']=w.ravel()
    d['metadata']=np.array(json.dumps(dict(width=2048,clone_of=sha(source),trained=False,kind='parity clone')))
    with target.open('xb') as fd:
        np.savez(fd,**d)
    with np.load(source,allow_pickle=False) as original, np.load(target,allow_pickle=False) as test:
        assert set(original.files)==set(test.files)
        for k in ('w1','b1'):
            q=test[k].reshape(-1,2,2,512)
            assert np.array_equal(q[:,:,0],q[:,:,1])
            assert np.array_equal(q[:,:,0].reshape(original[k].shape),original[k])
        assert np.array_equal(w.ravel(),test['w2']) and np.array_equal(original['b2'],test['b2'])


def build():
    assert __debug__ and not (R/'inputs.json').exists()
    assert sha(MAIN/'provenance.json')==PROVENANCE
    assert sha(PACKED/'inputs.json')==PARENT and sha(PACKED/'oracle-trial-14.json')==ORACLE
    assert sha(LIVE/'cases.json')==HISTORIES and sha(LIVE/'timing1.json')==OLD
    parent=read(PACKED/'inputs.json')
    assert parent['source']==SOURCE and parent['provenance']==PROVENANCE
    c=parent['engines']['trial']
    assert len(c)==8 and c['weights.npz']==sha(MAIN/'weights.npz')
    info={}
    for arm in ARMS:
        files={}
        (R/arm).mkdir()
        for name,h in c.items():
            src=PACKED/'trial'/name
            assert sha(src)==h
            dst=R/arm/name
            if arm=='trial' and name=='weights.npz':
                clone(src,dst)
            else:
                data=src.read_bytes()
                if arm=='trial' and name=='zeval.py':
                    assert data.count(b'if h==1024:')==1
                    data=data.replace(b'if h==1024:',b'if h==2048:')
                if arm=='trial' and name=='zengine.py':
                    assert data.count(b'1024')==3 and data.count(b'8200')==1
                    data=data.replace(b'1024',b'2048').replace(b'8200',b'16392')
                if name.endswith('.py'):
                    compile(data,name,'exec')
                put(dst,data)
            files[name]=sha(dst)
        info[arm]=files
    assert info['base']==c
    assert {k for k in c if c[k]!=info['trial'][k]}=={'zeval.py','zengine.py','weights.npz'}
    persist(R/'inputs.json',dict(engines=info,source=SOURCE,provenance=PROVENANCE,histories=HISTORIES,
            previous=OLD,parent=PARENT,oracle=ORACLE,protocol={f:sha(R/f) for f in SCRIPTS}))
    print('Verified equivalent-width inputs',verify(),info['trial']['weights.npz'])


def verify(arms=ARMS):
    assert __debug__
    lock=read(R/'inputs.json')
    assert lock['source']==SOURCE and lock['parent']==PARENT
    assert lock['protocol']=={f:sha(R/f) for f in SCRIPTS}
    for a in arms:
        assert a in ARMS
        for n,h in lock['engines'][a].items():
            assert sha(R/a/n)==h,(a,n)
    return sha(R/'inputs.json')


if __name__=='__main__':
    build()

"""Align archived engine-evaluation score vectors on identical 837 protected rows."""
import io
import json
import hashlib
import numpy as np

from distribution import A,B,blob
from inventory import table


def main():
    test=blob('ryzen/epoch4/training/test.json')
    assert hashlib.sha256(test).hexdigest()=='bc4ee21d3f80346a2cfe179212eb1bd0413b5d24d40b89c063f1bbaa0984e2f9'
    cases=json.loads(test)
    pc=np.array([sum(z.isalpha() for z in r['fen'].split()[0]) for r in cases])
    y=np.array([r['cp'] for r in cases])
    assert len(set((r['source'],r['cpu'],r['game']) for r in cases))==165
    assert len(pc)==837
    z=(pc>=21)&(pc<=28)
    masks={'all':pc>0,'5-8':pc<=8,'9-20':(pc>8)&(pc<=20),'21-28':z,
           '29-32':pc>28,'21-28_100':z&(abs(y)<=100),'21-28_51-200':z&(abs(y)>50)&(abs(y)<=200)}
    names={}
    registry={}
    def add(name,h,scores,mae=None):
        x=np.array(scores)
        assert x.shape==y.shape and len(h)==64
        if mae is not None:
            assert abs(float(np.abs(x-y).mean())-mae)<1e-8
        if h in registry:
            assert np.array_equal(x,registry[h])
        registry[h]=x
        if name:
            names[name]=h
    p='ryzen/epoch4/training/assessment/static.json'
    v=json.loads(blob(p))
    for pos,name in [(0,'Net4'),(4,'epoch4')]:
        a=v['scores'][pos]
        add(name,a['sha256'],v['per_row'][a['name']],a['mae'])
    v=json.loads(blob('ryzen/mirror-20261215/assessment/static.json'))['epoch-4.npz']
    add('mirror',v['compact'],v['mirror_cp'],v['mirror_mae'])
    recipes=[('ryzen/scale812','four'),('width512-20261216/training','h512_812m'),
             (A+'width512-k11','h512_k11'),(A+'width512-phase','h512_phase'),
             (A+'width512-joint','joint512'),(A+'product1024','product1024'),
             (B+'product2048','product2048'),(B+'product1024-cross','cross1024'),
             (B+'product1024-group','group1024')]
    validation={}
    for path,name in recipes:
        r=json.loads(blob(path+'/fast/run-4/verified.json'))
        validation[name]=r['history'][-1]
        for key,a in r['scores'].items():
            assert a['exact']==837
            add(key if key==name or key=='one' else None,a['sha256'],a['per_row'],a['mae'])
    for path,name in [(A+'sibling-train','preference'),(B+'product-value','value')]:
        h=json.loads(blob(path+'/run/result.json'))['export']['weights']
        with np.load(io.BytesIO(blob(path+'/run/comparison.npz')),allow_pickle=False) as v:
            assert np.array_equal(v['parent_test'],registry[names['product1024']])
            add(name,h,v['trial_test'])
    results=[]
    for name,h in names.items():
        x=registry[h]
        def err(mask):
            return round(float(np.abs(x[mask]-y[mask]).mean()),3)
        results.append([name,*[err(mask) for mask in masks.values()],validation.get(name,''),h])
    table('static.tsv',['net',*[f'{tag}_n{mask.sum()}' for tag,mask in masks.items()],'loss','sha256'],results)
    print(len(names),len(registry),len(y))


if __name__=='__main__':
    assert __debug__
    main()

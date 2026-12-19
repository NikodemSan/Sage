"""Create one training-verified product1024 build, no matches or benchmark launches."""
from pathlib import Path
import json,hashlib,shutil,sys
from configure import directory,sha,save
C=directory('net4-product1024-cost')
T=directory('net4-product1024')
D=directory('net4-product1024-export')
def J(p):return json.loads(p.read_bytes())
def snapshot():
    assert not D.exists()
    f=T/'fast';r=f/'run-4'
    ids=J(r/'verified.json')
    status=J(T/'pipeline.json')
    assert status['state']=='complete'
    net=sha(r/'epoch-4.npz')
    assert status['weights']==J(r/'deltas.json')['weights']==ids['exports']['epoch-4.npz']==net
    assert ids['steps']==198144 and ids['lock']==sha(f/'ready.json')+'-epochs-4'
    assert ids['optimizer']==sha(r/'resume.pt') and ids['log']==sha(r/'training.log')
    assert ids['scores']['product1024']['exact']==837 and J(r/'deltas.json')['compared']['legal']==23859
    assert J(f/'ready.json')['parent']==sha(T/'ready.json')
    for fold in (T,f):
        for name,h in J(fold/'ready.json')['files'].items(): assert sha(fold/name)==h,name
    for name,h in ids['exports'].items():assert sha(r/name)==h,name
    import numpy as np
    with np.load(r/'epoch-4.npz') as z:
        assert z['w1'].shape==(6145,1024) and z['w2'].shape==(8200,) and z['b1'].shape==(1024,)
        assert not np.array_equal(z['w1'][:,:512],z['w1'][:,512:])
        assert np.array_equal(z['w1'][-1],z['b1'])
        meta=json.loads(str(z['metadata']))
        assert meta['contract']['terms_per_side']==512 and meta['contract']['name']=='sage-k8-product1024'
        assert meta['training']['epoch']==4 and meta['training']['steps']==198144
    assert J(r/'deltas.json')['direct']['queries']==25541
    assert ids['history'][-1]<=J(directory('net4-width512/fast/run-4/status.json'))['history'][-1]*1.05
    controls=J(C/'sha256.json')
    assert controls['base/weights.npz']==ids['scores']['conventional512']['sha256']
    for name,h in controls.items():
        if name.startswith(('base/','product/')):assert sha(C/name)==h
    assert J(C/'summary.json')['meetsCostGate']
    for name in ('zboard.py','zeval.py'):assert sha(T/name)==controls['product/'+name]
    D.mkdir()
    B=D/'engine';B.mkdir()
    for name in ('zboard.py','zeval.py','zengine.py','sl_spec.py','agent.py','zsearch.py'):
        shutil.copyfile(C/'product'/name,B/name)
    shutil.copyfile(r/'epoch-4.npz',B/'weights.npz')
    hashes={p.name:sha(p) for p in B.iterdir()}
    assert hashes['weights.npz']==net
    delta=sorted(name for name in hashes if hashes[name]!=controls['base/'+name])
    assert delta==['weights.npz','zengine.py','zeval.py']
    save(D/'build.json',dict(hashes=hashes,default=controls['base/weights.npz'],delta=delta,lock=ids['lock'],steps=ids['steps'],
            source=sha(Path(__file__)),cost=sha(C/'sha256.json'),verification=sha(r/'verified.json')))
    return D,net,delta

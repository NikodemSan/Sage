"""Verify the frozen training gate and conditionally stage two private engines. No launcher."""
import sys,hashlib,json,shutil,subprocess
from pathlib import Path
U=Path(__file__).resolve().parent
D=U.parent
T=D/'net4-product1024-group';F=T/'fast';V=F/'run-4'
C=D/'net4-product1024-group-slice'
H=D/'net4-width512-trials'
A=D/'net4-product1024-match'
B=U/'engine'
M=D/'net4-product1024-group-match'
REF=D/'net4-product1024/fast/run-4/verified.json'
NET='b79b436f52db150db3ebed71172d80c88e9c16dee2babf6f78708534df212bd2'
HOLD={
    H/'configure.py':'d654be20099320d2282259c9722c0dc5e877084a8db728e208bafb6f5844215f',
    H/'assemble.py':'da2b2bcf3859561a224f00d79b0f25ca66ebc7a046817a7f8d3fb9763c7bd8e9',
    A/'postmatch-sha256.json':'0e28b32e9b0eca7004a963019e887a6a04ce83dd208d61538e31b81cc02754ac',
    REF:'283e5fecc342e3b465b7de7ab5ca7f031bcfb5d19b3670d65acfb6655e06e242',
    C/'sha256.json':'e9e5134e8c5a59f54ec4bd892b2d4964c0c9ebea8d321d1b5ef5197a1c30c63f',
    T/'ready.json':'ae956d7343c2b26e97b47ed30814dd288e4765072cc54e72b2032f8c830647d7',
    F/'ready.json':'812537ab20b77988f4b69023a69e2af527d9d6c1f278ec0b2525950cae76c932'}
def j(p):return json.loads(p.read_bytes())
def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def write(p,v):
    if p.exists():
        assert j(p)==v,p
        return
    with p.open('x',encoding='utf8',newline='\n') as f:json.dump(v,f,sort_keys=True,indent=1,allow_nan=False)
def inputs():
    for p,h in HOLD.items():assert sha(p)==h,p
    for p in ('spec.json','evidence/plan.json','pins.json'):assert sha(A/p)==j(A/'postmatch-sha256.json')[p]
    for d in (T,F):
        for p,h in j(d/'ready.json')['files'].items():assert sha(d/p)==h,p
    assert j(F/'ready.json')['parent']==sha(T/'ready.json')
    for p,h in j(C/'sha256.json').items():assert sha(C/p)==h,p
    assert j(C/'summary.json')['meetsCostGate'] and j(C/'summary.json')['speedPercent']>=-7.5
    spec=j(A/'spec.json')
    assert spec['clock']=='10+0.1' and spec['pairs']==300 and spec['panel']=='net4-width512-match'
    ctrl=spec['arms']['trial']
    assert ctrl['shape']==[6145,1024] and ctrl['network']==NET and ctrl['occupancy']
    for f,h in j(A/'pins.json')['trial'].items():assert sha(D/ctrl['path']/f)==h==sha(C/'base'/f)
    for f,h in spec['opening_files'].items():assert sha(D/spec['panel']/f)==h
    for f in ('zboard.py','zeval.py'):assert sha(T/f)==sha(C/'product'/f)
    pf=j(T/'preflight.json')
    assert pf['exact_outputs']==98304 and pf['steps']==0 and max(q['peak_mib'] for q in pf['timings'])<4096
    pins={p.relative_to(D).as_posix():v for p,v in HOLD.items()}
    for p in (U/'stage.py',U/'MATCH.md'):pins[p.relative_to(D).as_posix()]=sha(p)
    write(U/'pinned.json',pins)
    return spec
def assess():
    spec=inputs()
    status=j(T/'pipeline.json')
    assert status['state']=='complete' and j(V/'status.json')['state']=='complete'
    v=j(V/'verified.json');d=j(V/'deltas.json');old=j(REF)
    assert v['steps']==198144 and v['lock']==sha(F/'ready.json')+'-epochs-4'
    assert v['optimizer']==sha(V/'resume.pt') and v['log']==sha(V/'training.log')
    assert len(v['history'])==len(v['exports'])==4 and v['groups']==165
    for p,h in v['exports'].items():assert sha(V/p)==h
    h=sha(V/'epoch-4.npz')
    assert status['weights']==d['weights']==v['exports']['epoch-4.npz']==h and h!=NET
    assert d['compared']['legal']==23859 and d['direct']['queries']==25541
    s=v['scores']['group1024'];r=v['scores']['product1024']
    assert s['exact']==r['exact']==837 and s['sha256']==h and r['sha256']==NET
    assert r['per_row']==old['scores']['product1024']['per_row']
    assert r['mae']==old['scores']['product1024']['mae']
    import numpy as np
    with np.load(V/'epoch-4.npz',allow_pickle=False) as z:
        assert z['w1'].shape==(6145,1024) and z['w2'].shape==(16648,) and z['b1'].shape==(1024,)
        assert not np.array_equal(z['w1'][:,:512],z['w1'][:,512:])
        head=z['w2'].reshape(8,2081)
        assert np.all(np.count_nonzero(head[:,1024:2048],axis=1)>0)
        assert np.all(np.count_nonzero(head[:,2064:2080],axis=1)>0)
        assert np.array_equal(z['w1'][-1],z['b1'])
        info=json.loads(str(z['metadata']))
        assert info['contract']['groups']==16 and info['contract']['group_width']==32
        assert info['contract']['terms_per_side']==512 and info['contract']['name']=='sage-k8-group1024'
        assert info['training']['epoch']==4 and info['training']['steps']==198144
    a=old['history'][-1];b=v['history'][-1]
    assert a>0 and b>0
    gate=dict(validation=b<=1.05*a,protected=s['mae']<=1.05*r['mae'])
    result=dict(reference=NET,weights=h,validation=[a,b],decrease_pct=100*(a-b)/a,
          protected=[r['mae'],s['mae']],by_material=[r['by_material'],s['by_material']],
          delta=s['delta'],eligible=all(gate.values()),gate=gate,pins=sha(U/'pinned.json'),
          report=sha(V/'verified.json'),deltas=sha(V/'deltas.json'))
    write(U/'gate.json',result)
    print(json.dumps(result,indent=1))
    return result,spec
def prepare():
    x,spec=assess()
    assert x['eligible'] and not M.exists() and not B.exists()
    ctrl=spec['arms']['trial'];net=x['weights']
    B.mkdir()
    for f,h in j(A/'pins.json')['trial'].items():
        src=V/'epoch-4.npz' if f=='weights.npz' else C/'product'/f
        shutil.copyfile(src,B/f)
        assert sha(B/f)==(net if f=='weights.npz' else j(C/'sha256.json')['product/'+f])
    trial=dict(ctrl,path=U.name+'/engine',network=net,shape=[6145,1024])
    changes=sorted(f for f,h in j(A/'pins.json')['trial'].items() if sha(B/f)!=h)
    assert changes==['weights.npz','zengine.py','zeval.py']
    spec.update(arms=dict(control=ctrl,trial=trial),event='Sage Group 1024 vs Product 1024',
        question='Does a nonlinear readout over groups of paired products improve equal-clock strength?',changed=changes)
    plan=(U/'MATCH.md').read_text(encoding='utf8')+'\n\nTrial SHA-256 '+net+'.\n'
    files={'stage.py':U/'stage.py','pinned.json':U/'pinned.json','gate.json':U/'gate.json',
      'train.md':T/'PLAN.md','preflight.json':T/'preflight.json','ready.json':T/'ready.json','gpu.json':F/'ready.json',
      'verified.json':V/'verified.json','deltas.json':V/'deltas.json','cost.json':C/'summary.json',
      'parent.json':REF,'prior-games.json':A/'postmatch-sha256.json'}
    sys.path.insert(0,str(H))
    from configure import create
    create(M.name,spec,plan,[(name,f.relative_to(D).as_posix()) for name,f in files.items()])
    for args in (['referee.py'],['runner.py','freeze','engines','evidence']):
        subprocess.run([sys.executable,'-B',*args],cwd=M,check=True)
    target=j(M/'evidence/plan.json');ref=j(A/'evidence/plan.json')
    assert target['files']['control']==ref['files']['trial']
    assert target['files']['trial']=={**target['files']['control'],**{f:sha(B/f) for f in changes}}
    assert all(target[k]==ref[k] for k in ('schedule','timing','lanes','threads','dependencies','games_planned','import_limit_ms'))
    print('Frozen, no match launched',sha(M/'evidence/plan.json'))
if __name__=='__main__':
    assert __debug__ and len(sys.argv)==2
    {'inputs':inputs,'assess':assess,'prepare':prepare}[sys.argv[1]]()

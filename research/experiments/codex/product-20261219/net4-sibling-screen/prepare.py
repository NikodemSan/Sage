"""Conditional snapshot only. Creates no match or processes unless run explicitly after fitting."""
from pathlib import Path
import hashlib,json,shutil,subprocess,sys
U=Path(__file__).resolve().parent
W=U.parent
H=W/'net4-width512-trials'
A=W/'net4-product1024-match'
R=W/'net4-sibling-train'
V=R/'run'
B=U/'engine'
DEST=W/'net4-sibling-match'
NET='b79b436f52db150db3ebed71172d80c88e9c16dee2babf6f78708534df212bd2'

def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def j(p):return json.loads(p.read_bytes())
def check(report):
    d=report['holdout']['regret_cp']
    assert d['parent']>0 and d['parent_minus_trial']>=.02*d['parent'] and d['ci95'][0]>0
    assert report['sf18_500k']['regret_cp']['parent_minus_trial']>0
    v,m=report['validation'],report['engine']
    assert v['trial']<=1.01*v['parent'] and m['trial']['mae']<=m['parent']['mae']+1
    assert report['warrants_games'] and len(report['gate'])==5 and all(report['gate'].values())

def prepare():
    assert __debug__ and not DEST.exists() and not B.exists()
    assert sha(H/'configure.py')=='d654be20099320d2282259c9722c0dc5e877084a8db728e208bafb6f5844215f'
    assert sha(H/'assemble.py')=='da2b2bcf3859561a224f00d79b0f25ca66ebc7a046817a7f8d3fb9763c7bd8e9'
    assert sha(A/'postmatch-sha256.json')=='0e28b32e9b0eca7004a963019e887a6a04ce83dd208d61538e31b81cc02754ac'
    for key in ('spec.json','evidence/plan.json','pins.json'):
        assert sha(A/key)==j(A/'postmatch-sha256.json')[key]
    state=j(R/'status.json')
    assert state['stage']=='complete' and state['result']==sha(V/'result.json') and state['warrants_games']
    report=j(V/'result.json')
    check(report)
    assert report['pins']['parent_model']==NET
    for f,h in report['pins']['files'].items():assert sha(W/f)==h,f
    for f,h in report['checksums'].items():assert sha(V/f)==h,f
    delta=j(V/'incremental.json')
    net=sha(V/'candidate.npz')
    assert net==delta['weights']==report['export']['weights']==state['weights'] and net!=NET
    assert delta['compared']['legal']==23859 and delta['direct']['queries']==25541
    spec=j(A/'spec.json')
    ctrl=spec['arms']['trial']
    assert spec['pairs']==300 and spec['clock']=='10+0.1' and spec['panel']=='net4-width512-match'
    assert ctrl['network']==NET and ctrl['shape']==[6145,1024] and ctrl['occupancy']
    pins=j(A/'pins.json')['trial']
    assert all(sha(W/ctrl['path']/f)==v for f,v in pins.items())
    for f,h in spec['opening_files'].items():assert sha(W/spec['panel']/f)==h
    import numpy as np
    with np.load(W/ctrl['path']/'weights.npz',allow_pickle=False) as a,np.load(V/'candidate.npz',allow_pickle=False) as b:
        assert set(a.files)==set(b.files)
        for k in b.files:
            if k=='metadata':assert json.loads(str(a[k]))['contract']==json.loads(str(b[k]))['contract']
            else:assert a[k].shape==b[k].shape and a[k].dtype==b[k].dtype
        assert np.array_equal(b['w1'][-1],b['b1']) and not np.array_equal(a['w1'],b['w1'])
    B.mkdir()
    for f,h in pins.items():
        shutil.copyfile(V/'candidate.npz' if f=='weights.npz' else W/ctrl['path']/f,B/f)
        assert sha(B/f)==(net if f=='weights.npz' else h)
    trial=dict(ctrl,path=U.name+'/engine',network=net)
    spec.update(arms=dict(control=ctrl,trial=trial),event='Sage Product 1024 sibling vs parent',
                question='Does learning quiet sibling comparisons improve Product 1024 at equal clock?',
                changed=['weights.npz'])
    plan=(U/'PLAN.md').read_text(encoding='utf8')+'\nCandidate SHA-256 '+net+'.\n'
    inputs=[(f.name,f.relative_to(W).as_posix()) for f in (
        Path(__file__),V/'result.json',V/'incremental.json',R/'PLAN.md',R/'preflight.json',
        R/'status.json',W/'net4-sibling-source/pilot/manifest.json',A/'postmatch-sha256.json')]
    sys.path.insert(0,str(H))
    from configure import create
    create(DEST.name,spec,plan,inputs)
    for args in [['referee.py'],['runner.py','freeze','engines','evidence']]:
        subprocess.run([sys.executable,'-B',*args],cwd=DEST,check=True)
    target=j(DEST/'evidence/plan.json')
    ref=j(A/'evidence/plan.json')
    assert target['files']['control']==ref['files']['trial']
    assert target['files']['trial']==dict(target['files']['control'],**{'weights.npz':net})
    assert all(target[k]==ref[k] for k in ('schedule','timing','lanes','threads','dependencies','games_planned','import_limit_ms'))
    print('Setup complete only',sha(DEST/'evidence/plan.json'))
if __name__=='__main__':prepare()

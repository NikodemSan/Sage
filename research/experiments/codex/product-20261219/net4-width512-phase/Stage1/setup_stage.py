"""Prepare once, without importing Sage, starting Stockfish or launching lanes."""
from pathlib import Path
import importlib.metadata as md
import hashlib, json, os, shutil, sys
ROOT=Path(__file__).resolve().parent
BASE=ROOT.parents[1]
OUT=ROOT/'evidence'
ENG=ROOT/'engine'
LAUNCHER=Path(os.environ['LOCALAPPDATA'])/'SageOps/benchmark.py'
SF=BASE/'net4-search-scaling-inputs/stockfish/stockfish-windows-x86-64-avx2.exe'
ARMS='BC'
CPUS=[0,2,4,6,8,10]
WEIGHTS={'B':'04384baf00ee8e6cd9b7362168939c95d9a13893fdc8fe68425a2a5cbdd01982'}
MODELS={'B':'conventional 512','C':'phase 14 split 512'}
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p): return json.loads(p.read_bytes())
def versions(): return {k:md.version(k) for k in ('chess','llvmlite','numba','numpy')}

if (OUT/'plan.json').exists(): WEIGHTS['C']=read(OUT/'plan.json')['weights']['C']
def prepare():
    assert not OUT.exists() and not ENG.exists()
    lock=ROOT.parent/'ready.json'
    assert sha(lock)=='46c13b6d8e606536db03d200041dd4e97c9eff334e27d4f61636ba39acda6fa0'
    files=read(lock)['files']
    assert sha(ROOT/'sample.json')=='51254dc2dbe9269616c6300ec576e4c0f423c29a31267cf63252a334065d4a42'
    assert read(ROOT.parent/'pipeline.json')['state']=='complete'
    training=ROOT.parent/'fast/run-4'
    report=read(training/'verified.json')
    assert report['steps']==198144
    WEIGHTS['C']=report['exports']['epoch-4.npz']
    assert report['lock']=='3624fb9d8077220c8122aa792c91f3c032459bcfc942092e57dca01ae721194f-epochs-4'
    assert all(v['exact']==837 for v in report['scores'].values())
    assert read(training/'deltas.json')['weights']==WEIGHTS['C']==read(ROOT.parent/'pipeline.json')['weights']
    assert read(training/'deltas.json')['compared']['switch']==92
    for f,h in files.items():assert sha(ROOT.parent/f)==h
    for f,h in read(ROOT.parent/'fast/ready.json')['files'].items():assert sha(ROOT.parent/'fast'/f)==h
    assert sha(training/'training.log')==report['log']
    assert sha(training/'resume.pt')==report['optimizer']
    for f,h in report['exports'].items():assert sha(training/f)==h
    paths={'B':BASE/'net4-width512/fast/run-4/epoch-4.npz','C':training/'epoch-4.npz'}
    sources={}
    import subprocess
    for p in (BASE/'net4-width512-phase-cost/k8').glob('*.py'):
        assert p.read_bytes()==subprocess.check_output(['git','-C',str(BASE/'sage-public-research'),'show','5df4e2f5bfe9abeb8fe37f190eafb56ff0614f38:sage_epyc/'+p.name])
        sources[p.name]=p if p.name!='zeval.py' else ROOT.parent/p.name
    assert set(sources)=={'agent.py','zengine.py','zsearch.py','zboard.py','zeval.py','sl_spec.py'}
    for a,p in paths.items(): assert sha(p)==WEIGHTS[a],a
    assert sha(SF)=='c86215fa1977d53b82ed854540a4c7b025be4cd042276c85ba3de53fb9118911'
    ENG.mkdir()
    for f,p in sources.items(): shutil.copyfile(p,ENG/f)
    for a,p in paths.items(): shutil.copyfile(p,ENG/(a+'.npz'))
    OUT.mkdir()
    freeze()

def freeze():
    assert not (OUT/'job-status.json').exists() and not list(OUT.glob('cpu*'))
    required=['sample.json','sample.py','setup_stage.py','runner.py','report.py','control.py',
              'Start.cmd','Status.cmd','PLAN.md','selftest.py','prepare.py']
    sources=[ROOT/f for f in required]+list(ENG.glob('*.py'))+list(ENG.glob('*.npz'))
    plan=dict(primary='C-B',adapter='phase14',source='5df4e2f5bfe9abeb8fe37f190eafb56ff0614f38',weights=WEIGHTS,arms=MODELS,
        files={p.relative_to(ROOT).as_posix():sha(p) for p in sources},launcher=sha(LAUNCHER),
        sf=sha(SF),python=sys.version,versions=versions(),lanes=CPUS,ms=2000,judge_nodes=800000,
        games=720,positions=720,seed=17122614,bootstrap=20000)
    (OUT/'plan.json').write_text(json.dumps(plan,indent=2))
    (ROOT/'plan.sha256').write_text(sha(OUT/'plan.json')+'\n')
    print('Frozen',sha(OUT/'plan.json'))

def validate():
    if not __debug__: raise RuntimeError('Assertions must be enabled')
    path=OUT/'plan.json'
    assert sha(path)==(ROOT/'plan.sha256').read_text().strip()
    plan=read(path)
    assert plan['python']==sys.version and plan['versions']==versions()
    assert plan['weights']==WEIGHTS and plan['lanes']==CPUS and plan['arms']==MODELS
    for f,h in plan['files'].items(): assert sha(ROOT/f)==h,f
    for a,h in WEIGHTS.items(): assert sha(ENG/(a+'.npz'))==h
    assert sha(SF)==plan['sf'] and sha(LAUNCHER)==plan['launcher']
    assert not any(k.startswith('SAGE_') for k in os.environ),'Remove custom Sage environment settings'
    return plan
if __name__=='__main__':prepare()

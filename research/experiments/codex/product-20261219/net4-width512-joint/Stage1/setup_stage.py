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
ARMS='ABC'
CPUS=[0,2,4,6,8,10]
WEIGHTS={
    'A':'e6ddee59172260668b4bb16c4a2ec58bb2e718eb93fb973739431511354b3194',
    'B':'04384baf00ee8e6cd9b7362168939c95d9a13893fdc8fe68425a2a5cbdd01982',
    'C':'bc7eb6f83aa516ab4164209cca067a1c5daa1929b609b2e24713ef8b8138123f'}
MODELS={'A':'203M x4 epoch four (256)','B':'812M x4 conventional 512','C':'812M x4 joint 512'}
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p): return json.loads(p.read_bytes())
def versions(): return {k:md.version(k) for k in ('chess','llvmlite','numba','numpy')}

def prepare():
    assert not OUT.exists() and not ENG.exists()
    lock=ROOT.parent/'ready.json'
    assert sha(lock)=='0c035f88ce4219756caf03ea6123b04b6c207d7af2c09c851050db9249c8c86d'
    files=read(lock)['files']
    assert sha(ROOT/'sample.json')=='2574c69a80365885202b0014fae34f6c0059d48cec56d8743146e5b9b0ca59ba'
    assert read(ROOT.parent/'pipeline.json')['state']=='complete'
    training=ROOT.parent/'fast/run-4'
    report=read(training/'verified.json')
    assert report['steps']==198144 and report['exports']['epoch-4.npz']==WEIGHTS['C']
    assert read(training/'deltas.json')['weights']==WEIGHTS['C']
    paths={'A':BASE/'net4-data-rebuild/fast/run/epoch-4.npz',
           'B':ROOT.parent/'timing/pin/weights.npz','C':training/'epoch-4.npz'}
    sources={}
    for name,digest in files.items():
        if name.startswith('timing/tail/') and name.endswith('.py'):
            path=ROOT.parent/name
            assert sha(path)==digest,name
            sources[path.name]=path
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
              'Start.cmd','Status.cmd','PLAN.md','selftest.py']
    sources=[ROOT/f for f in required]+list(ENG.glob('*.py'))+list(ENG.glob('*.npz'))
    plan=dict(primary='C-B',practical='C-A',adapter='joint-3-16',source='5df4e2f5bfe9abeb8fe37f190eafb56ff0614f38',weights=WEIGHTS,arms=MODELS,
        files={p.relative_to(ROOT).as_posix():sha(p) for p in sources},launcher=sha(LAUNCHER),
        sf=sha(SF),python=sys.version,versions=versions(),lanes=CPUS,ms=2000,judge_nodes=800000,
        games=120,positions=720,seed=16122602,bootstrap=20000)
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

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
PRIOR=ROOT.parent/'Stage1'
CPUS=[0,2,4,6,8,10]
WEIGHTS={
    'B':'04384baf00ee8e6cd9b7362168939c95d9a13893fdc8fe68425a2a5cbdd01982',
    'C':'bc7eb6f83aa516ab4164209cca067a1c5daa1929b609b2e24713ef8b8138123f'}
MODELS={'T':'Archived joint 512 (2s)','B':'812M x4 conventional 512','C':'812M x4 joint 512'}
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p): return json.loads(p.read_bytes())
def versions(): return {k:md.version(k) for k in ('chess','llvmlite','numba','numpy')}

def prepare():
    assert not OUT.exists() and not ENG.exists()
    previous=PRIOR/'evidence'
    assert sha(previous/'plan.json')=='5b95b57f5d624de365c1809400b0f27f900708bba1b8af76cca7be38e23ecca6'
    assert sha(previous/'SUMMARY.json')=='81532dfe1e7db859ec9fca2b0ab954f58532e4b9db07ce125c3bd36736ddfda0'
    plan=read(previous/'plan.json')
    assert sha(ROOT/'sample.json')==plan['files']['sample.json']
    assert sha(SF)==plan['sf'] and sha(LAUNCHER)==plan['launcher']
    assert plan['versions']==versions() and plan['python']==sys.version
    assert read(previous/'job-status.json')['status']=='verified'
    table={}
    for lane in read(previous/'SUMMARY.json')['lanes']:
        path=previous/('cpu'+str(lane['cpu']))/'search.jsonl'
        assert sha(path)==lane['hashes']['search.jsonl']
        for raw in path.read_bytes().splitlines()[1:]:
            row=json.loads(raw)
            control=row['choices']['B']
            stats=control['info']['stats']
            cap=stats['nodes'] if stats['stop'] else 1344128
            if not stats['stop']:assert abs(control['cp'])>29000
            table[row['key']]=dict(fen=row['fen'],cap=cap,control=control,timed=row['choices']['C'])
    assert len(table)==720
    assert sum(not r['control']['info']['stats']['stop'] for r in table.values())==2
    with (ROOT/'reference.json').open('x') as out:json.dump(table,out)
    ENG.mkdir()
    for name,h in plan['files'].items():
        if not name.startswith('engine/') or name=='engine/A.npz':continue
        src=PRIOR/name
        assert sha(src)==h
        shutil.copyfile(src,ROOT/name)
    def patch(filename, replacements):
        path=ENG/filename
        src=path.read_text()
        for before,after in replacements:
            assert src.count(before)==1
            src=src.replace(before,after)
        path.write_text(src,newline='\n')
    patch('zsearch.py',[
        ('SI_SIZE = 12','SI_NODE_CAP = 12\nSI_SIZE = 13'),
        ('    sinfo[SI_CHECK] += 1','    if sinfo[SI_NODE_CAP] and sinfo[SI_NODES] >= sinfo[SI_NODE_CAP]:\n        sinfo[SI_STOP] = 1\n        return\n    sinfo[SI_CHECK] += 1')])
    patch('zengine.py',[
        ('allow_rescue: bool = True) -> tuple','allow_rescue: bool = True, node_cap: int = 0) -> tuple'),
        ('        self.sinfo[zs.SI_GEN] = generation','        self.sinfo[zs.SI_NODE_CAP] = node_cap\n        self.sinfo[zs.SI_GEN] = generation')])
    for a,h in WEIGHTS.items():assert sha(ENG/(a+'.npz'))==h
    OUT.mkdir()
    freeze()

def freeze():
    assert not (OUT/'job-status.json').exists() and not list(OUT.glob('cpu*'))
    required=['sample.json','reference.json','setup_stage.py','runner.py','report.py','control.py',
              'Start.cmd','Status.cmd','PLAN.md','selftest.py']
    sources=[ROOT/f for f in required]+list(ENG.glob('*.py'))+list(ENG.glob('*.npz'))
    plan=dict(primary='C-B',secondary='C-T',timed_plan=sha(PRIOR/'evidence/plan.json'),budget='B nodes per board, 1344128 for two early mates',adapter='joint-3-16',source='5df4e2f5bfe9abeb8fe37f190eafb56ff0614f38',weights=WEIGHTS,arms=MODELS,
        files={p.relative_to(ROOT).as_posix():sha(p) for p in sources},launcher=sha(LAUNCHER),
        sf=sha(SF),python=sys.version,versions=versions(),lanes=CPUS,watchdog_ms=120000,judge_nodes=800000,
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

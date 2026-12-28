"""Run and verify a single fixed half in the foreground from its private directory."""
import os
import sys
import json
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
import subprocess
import shutil
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
import time
import ctypes

ROOT=Path(__file__).resolve().parent
OUT=ROOT/'evidence'
ENG=ROOT/'engines'
LANES=(0,2,4,6,8,10)
FLAGS=subprocess.CREATE_NO_WINDOW|subprocess.BELOW_NORMAL_PRIORITY_CLASS
for k in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMBA_NUM_THREADS'):
    os.environ[k]='1'


def read(p):
    return json.loads(p.read_bytes())


def status(**data):
    tmp=OUT/'job-status.tmp'
    with tmp.open('x',encoding='utf8',newline='\n') as f:
        f.write(json.dumps(data,sort_keys=True)+'\n')
    tmp.replace(OUT/'job-status.json')


def child(*args):
    return [sys.executable,'-B',*map(str,args)]


def warm(arm):
    # Each model starts from its own source and cache, prior to the launch checks.
    assert arm in ('control','trial')
    d=ENG/arm
    cache=d/'__numba_cache__'
    assert not cache.exists()
    k=ctypes.WinDLL('kernel32',use_last_error=True)
    assert k.SetProcessAffinityMask(ctypes.c_void_p(-1),ctypes.c_size_t(1<<10))
    os.environ['NUMBA_CACHE_DIR']=str(cache/'0')
    sys.path.insert(0,str(d))
    import agent
    assert agent.TB is not None and agent.WEIGHTS==read(ROOT/'pins.json')[arm]['weights.npz']
    assert Path(agent.__file__).resolve()==d/'agent.py'
    assert any((cache/'0').rglob('*.nbc'))
    for cpu in LANES[1:]:
        shutil.copytree(cache/'0',cache/str(cpu))
    print('Prepared independent per-lane caches',arm,flush=True)


def commands(action,cpu):
    return child(ROOT/'runner.py',action,ENG,OUT,cpu)


def verify_lane(cpu):
    path=OUT/f'cpu{cpu}'/'verification.json'
    assert not path.exists()
    result=subprocess.run(commands('verify',cpu),check=True,cwd=ROOT,stdout=subprocess.PIPE,creationflags=FLAGS)
    record=json.loads(result.stdout)
    assert record['cpu']==cpu and len(record['games'])==50
    with path.open('xb') as f:
        f.write(result.stdout)


def verify():
    assert all((OUT/f'cpu{cpu}'/'match.pgn').exists() for cpu in LANES)
    with ThreadPoolExecutor(len(LANES)) as pool:
        list(pool.map(verify_lane, LANES))
    result=subprocess.run(child('runner.py','summary','evidence'),check=True,cwd=ROOT,
                          stdout=subprocess.PIPE,creationflags=FLAGS)
    record=json.loads(result.stdout)
    with (OUT/'SUMMARY.json').open('x', encoding='utf8',newline='\n') as f:
        f.write(json.dumps(record,indent=2,sort_keys=True)+'\n')
    assert record['games']==300
    status(status='verified',summary='SUMMARY.json')
    print('Replay complete',record['trial_wdl'],record['usable_as_strength_screen'],flush=True)
    assert record['usable_as_strength_screen']
    action='first' if ROOT.name=='first' else 'both'
    subprocess.run(child('combine.py',action),cwd=ROOT.parent,check=True,creationflags=FLAGS)


def main():
    assert __debug__ and sys.version_info[:3]==(3,12,10) and Path.cwd()==ROOT
    assert ROOT.name in ('first','second') and not (OUT/'launch.json').exists()
    assert not any((OUT/f'cpu{k}').exists() for k in LANES)
    assert not any(k.startswith(('NUMBA_','SAGE_')) for k in os.environ if k!='NUMBA_NUM_THREADS')
    import runner
    from launch_check import free_gib, preflight, verify_launch
    plan,_=runner.validate(ENG,OUT)
    assert plan['lanes']==list(LANES)
    assert read(ROOT.parent/'frozen.json')['plans'][plan['half']]==runner.sha(OUT/'plan.json')
    assert plan['half']==int(ROOT.name=='second')
    if plan['half']:
        assert read(ROOT.parent/'first-result.json')['decision']=='finish_second_half'
        subprocess.run(child('combine.py','first'),cwd=ROOT.parent,check=True,creationflags=FLAGS)
    for cpu in LANES:
        for action in ('run','verify'):
            assert commands(action,cpu)==child(ROOT/'runner.py',action,ENG.resolve(),OUT.resolve(),cpu)
            assert all(d.is_absolute() and d.is_dir() for d in runner.build_paths(ENG).values())
    assert free_gib()>4.5
    for a in ('control','trial'):
        subprocess.run(child('session.py','warm',a),cwd=ROOT,check=True,creationflags=FLAGS)
    preflight()
    assert read(OUT/'preflight-host.json')['minimum_free_gib']>1.75 and free_gib()>4.5
    job=dict(pid=os.getpid(),cores=LANES)
    runner.json_file(OUT/'launch.json',job)
    status(status='running',**job)
    with ExitStack() as stack:
        jobs=[]
        for cpu in LANES:
            log=stack.enter_context((OUT/f'cpu{cpu}-job.log').open('xb'))
            jobs.append(subprocess.Popen(commands('run',cpu),cwd=ROOT,
                              stdout=log,stderr=subprocess.STDOUT,creationflags=FLAGS))
        try:
            verify_launch()
            print('All six lanes confirmed',flush=True)
        finally:
            codes=[p.wait() for p in jobs]
        if any(codes):
            status(status='worker_failure',codes=codes)
            raise RuntimeError(codes)
    status(status='replaying',**job)
    verify()


if __name__=='__main__':
    if sys.argv[1:] and sys.argv[1]=='warm':
        warm(sys.argv[2])
    else:
        assert sys.argv[1:]==['run']
        main()

"""Run and verify a single fixed match in the foreground from its private directory."""
import os
import sys
import json
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
import subprocess
import checkpoints as cp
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
    assert record['cpu']==cpu and len(record['games'])==60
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
    assert record['games']==360
    status(status='verified',summary='SUMMARY.json')
    print('Replay complete',record['trial_wdl'],record['usable_as_strength_screen'],flush=True)
    assert record['usable_as_strength_screen']
    action='match'
    subprocess.run(child('combine.py',action),cwd=ROOT.parent,check=True,creationflags=FLAGS)


def prefix(cpu):
    proc=subprocess.run(commands('prefix',cpu),check=True,cwd=ROOT,
                        stdout=subprocess.PIPE,creationflags=FLAGS)
    return json.loads(proc.stdout)


def verify_one(cpu,segment,offset,start,pid):
    from launch_check import read_json, sha, PLAN, affinity, utc_now, free_gib
    launch = read_json(cp.launch_file(OUT,segment))
    plan_hash = sha(OUT / "plan.json")
    assert launch["pid"]==os.getpid() and launch["cores"]==list(LANES)
    ready = {}
    end = time.monotonic() + 75
    while len(ready) < 1:
        status = read_json(OUT / "job-status.json")
        if status["status"] not in ("launching", "running"):
            raise RuntimeError(status)
        if time.monotonic() > end:
            raise TimeoutError(f"Startup verified on {sorted(ready)}; see per-core logs")
        path = OUT / f"cpu{cpu}" / "match.jsonl"
        if not path.exists():
            time.sleep(1)
            continue
        with path.open("rb") as stream:
            stream.seek(offset)
            lines = [stream.readline() for _ in range(3 if start else 4)]
        if not all(line.endswith(b"\n") for line in lines):
            time.sleep(1)
            continue
        if not start:
            setup=json.loads(lines.pop(0))
            assert setup["event"] == "setup" and setup["cpu"] == cpu and setup["pid"]==pid
            assert setup["plan_sha256"] == plan_hash
        first_import, second_import, move = map(json.loads, lines)
        scheduled = PLAN["schedule"][str(cpu)][start]
        for side, row in zip(("white", "black"), (first_import, second_import)):
            assert row["event"] == "init" and row["accepted"] and row["error"] is None, row
            assert row["engine"] == scheduled[side] and row["pair"] == scheduled["round"]
        assert move["event"] == "move" and move["failure"] is None and move["pair"] == scheduled["round"], move
        assert move["request"]["fen"] == scheduled["fen"]
        mask = affinity(pid)
        assert mask == 1 << cpu
        ready[cpu] = dict(pid=pid, affinity_mask=mask, round=move["pair"],
                          opening=scheduled["opening"], first_move=move["response"]["move"],
                          imports_ms={row["engine"]: row["elapsed_ms"] for row in (first_import, second_import)})
    return dict(**ready[cpu],utc=utc_now(),free_gib=free_gib())

def main(resume):
    assert __debug__ and sys.version_info[:3]==(3,12,10) and Path.cwd()==ROOT
    assert ROOT.name=='match'
    if resume:
        state=read(OUT/'job-status.json')
        assert state['status']=='paused'
        segment=state['segment']+1
    else:
        assert not (OUT/'launch.json').exists()
        assert not any((OUT/f'cpu{k}').exists() for k in LANES)
        segment=0
    assert not any(k.startswith(('NUMBA_','SAGE_')) for k in os.environ if k!='NUMBA_NUM_THREADS')
    import runner
    from launch_check import free_gib, preflight, verify_launch
    plan,_=runner.validate(ENG,OUT)
    assert plan['lanes']==list(LANES)
    assert read(ROOT.parent/'frozen.json')['plans'][plan['half']]==runner.sha(OUT/'plan.json')
    assert plan['half']==0 and plan['games_planned']==360
    assert plan['timing']==dict(initial_ms=120000,increment_ms=500,max_ply=600)
    import prepare
    prepare.qualify()
    for cpu in LANES:
        for action in ('run','verify'):
            assert commands(action,cpu)==child(ROOT/'runner.py',action,ENG.resolve(),OUT.resolve(),cpu)
            assert all(d.is_absolute() and d.is_dir() for d in runner.build_paths(ENG).values())
    from launch_check import utc_now
    prior=runner.sha(OUT/'plan.json')
    counts,previous=cp.trace(OUT,plan,prior,segment)
    if resume:
        assert state['checkpoint']==previous
        assert all(any((ENG/arm/'__numba_cache__'/str(cpu)).rglob('*.nbc'))
                   for cpu in LANES for arm in ('control','trial'))
    else:
        while free_gib()<2.5:
            time.sleep(15)
        for a in ('control','trial'):
            subprocess.run(child('session.py','warm',a),cwd=ROOT,check=True,creationflags=FLAGS)
        while free_gib()<2.5:
            time.sleep(15)
        preflight()
    assert read(OUT/'preflight-host.json')['minimum_free_gib']>1.75
    active=[cpu for cpu in LANES if counts[str(cpu)]<len(plan['schedule'][str(cpu)])]
    assert active
    job=dict(pid=os.getpid(),cores=list(LANES),segment=segment,previous=previous)
    cp.put(cp.launch_file(OUT,segment),**job)
    status(status='running',**job)
    ready={}
    def headroom():
        initial=time.monotonic()
        while True:
            for p in jobs:
                if p.poll() not in (None,0):raise RuntimeError('prior worker failure')
            available=free_gib()
            if available<2.50:
                time.sleep(15)
                initial=time.monotonic()
                continue
            if time.monotonic()-initial>=12:return available
            time.sleep(1)

    with ExitStack() as stack:
        jobs=[]
        try:
            for cpu in active:
                before=headroom()
                start=counts[str(cpu)]
                offset=(OUT/f'cpu{cpu}'/'match.jsonl').stat().st_size if start else 0
                log=stack.enter_context((OUT/f'cpu{cpu}-job-{segment}.log').open('xb'))
                p=subprocess.Popen([*commands('run',cpu),'--segment',str(segment)],cwd=ROOT,stdout=log,
                                  stderr=subprocess.STDOUT,creationflags=FLAGS)
                jobs.append(p)
                ready[cpu]=verify_one(cpu,segment,offset,start,p.pid)
                ready[cpu]['before_gib']=before
                assert ready[cpu]['pid']==p.pid
                print('Started lane',cpu,ready[cpu]['utc'],'available GiB',round(ready[cpu]['free_gib'],2),flush=True)
            state=read(OUT/'job-status.json')
            assert state==dict(status='running',**job)
            cp.put(cp.verified_file(OUT,segment),utc=utc_now(),supervisor=state,
                      plan_sha256=runner.sha(OUT/'plan.json'),first_move_by_cpu=ready,free_gib=free_gib())
            print('Confirmed',len(active),'lanes for segment',segment,flush=True)
        finally:
            codes=[p.wait() for p in jobs]
        if any(codes):
            status(status='worker_failure',codes=codes)
            raise RuntimeError(codes)
    status(status='replaying',**job)
    if cp.request_path(OUT,segment).is_file():
        with ThreadPoolExecutor(len(LANES)) as pool:
            rows=dict(zip(LANES,pool.map(prefix, LANES),strict=True))
        if sum(x['games'] for x in rows.values())!=plan['games_planned']:
            h=cp.seal(OUT,plan,prior,segment,rows,utc_now())
            status(status='paused',segment=segment,checkpoint=h)
            print('Paused at verified pair boundaries',h,flush=True)
            return
    verify()


if __name__=='__main__':
    assert __debug__
    if sys.argv[1:] and sys.argv[1]=='warm':
        warm(sys.argv[2])
    elif sys.argv[1:]==['pause']:
        from datetime import datetime,timezone
        cp.request(OUT,datetime.now(timezone.utc).isoformat())
        print('Pause requested. Wait for the verified checkpoint before closing.')
    else:
        assert sys.argv[1:] in (['run'],['resume'])
        main(sys.argv[1]=='resume')

"""Start the six frozen lanes as memory permits after an already verified preflight."""
from pathlib import Path
import os,sys,time,subprocess,json
from contextlib import ExitStack
sys.path.insert(0,str(Path(__file__).resolve().parent/'match'))
from session import ROOT, OUT, ENG, LANES, FLAGS, child, read, commands, status, verify

from launch_check import read_json, sha, PLAN, affinity, utc_now, free_gib

def verify_one(cpu):
    launch = read_json(OUT / "launch.json")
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
        with path.open(encoding="utf-8") as stream:
            lines = [stream.readline() for _ in range(4)]
        if not all(line.endswith("\n") for line in lines):
            time.sleep(1)
            continue
        setup, first_import, second_import, move = map(json.loads, lines)
        assert setup["event"] == "setup" and setup["cpu"] == cpu
        assert setup["plan_sha256"] == plan_hash
        scheduled = PLAN["schedule"][str(cpu)][0]
        for side, row in zip(("white", "black"), (first_import, second_import)):
            assert row["event"] == "init" and row["accepted"] and row["error"] is None, row
            assert row["engine"] == scheduled[side] and row["pair"] == scheduled["round"]
        assert move["event"] == "move" and move["failure"] is None and move["pair"] == scheduled["round"], move
        assert move["request"]["fen"] == scheduled["fen"]
        mask = affinity(setup["pid"])
        assert mask == 1 << cpu
        ready[cpu] = dict(pid=setup["pid"], affinity_mask=mask, round=move["pair"],
                          opening=scheduled["opening"], first_move=move["response"]["move"],
                          imports_ms={row["engine"]: row["elapsed_ms"] for row in (first_import, second_import)})
    return dict(**ready[cpu],utc=utc_now(),free_gib=free_gib())

def main():
    assert __debug__ and sys.version_info[:3]==(3,12,10) and Path.cwd()==ROOT
    assert ROOT.name=='match' and not (OUT/'launch.json').exists()
    assert not any((OUT/f'cpu{k}').exists() for k in LANES)
    assert not any(k.startswith(('NUMBA_','SAGE_')) for k in os.environ if k!='NUMBA_NUM_THREADS')
    import runner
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
    assert runner.sha(OUT/'plan.json')=='e62c1276099a5182e839e608e8c91d0053766c0772ef7245169cb50eb4f70492'
    assert read(OUT/'preflight-host.json')['minimum_free_gib']>1.75
    import chess
    for cpu in LANES:
        f=read(OUT/f'preflight-cpu{cpu}.json')
        assert f['cpu']==cpu and set(f['imports_ms'])=={'trial','control'}
        assert f['imports_ms']==read(OUT/'preflight-host.json')['imports_ms'][str(cpu)]
        assert max(f['imports_ms'].values())<=plan['import_limit_ms']
        assert len(f['replies'])==2 and {r['engine'] for r in f['replies']}==set(f['imports_ms'])
        for r in f['replies']:
            assert chess.Board(f['fen']).parse_uci(r['reply']['move'])
            assert not r['reply']['fallback']
            assert any((ENG/r['engine']/'__numba_cache__'/str(cpu)).rglob('*.nbc'))
    # Each new lane reserves 0.75 GiB in addition to the existing 1.75 GiB host margin.
    # Measure long enough to avoid the brief gaps between games. No outcome input.
    job=dict(pid=os.getpid(),cores=LANES)
    runner.json_file(OUT/'launch.json',job)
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
            for cpu in LANES:
                before=headroom()
                log=stack.enter_context((OUT/f'cpu{cpu}-job.log').open('xb'))
                p=subprocess.Popen(commands('run',cpu),cwd=ROOT,stdout=log,
                                  stderr=subprocess.STDOUT,creationflags=FLAGS)
                jobs.append(p)
                ready[cpu]=verify_one(cpu)
                ready[cpu]['before_gib']=before
                assert ready[cpu]['pid']==p.pid
                print('Started lane',cpu,ready[cpu]['utc'],'available GiB',round(ready[cpu]['free_gib'],2),flush=True)
            state=read(OUT/'job-status.json')
            assert state==dict(status='running',pid=os.getpid(),cores=list(LANES))
            runner.json_file(OUT/'launch-verification.json',dict(utc=utc_now(),supervisor=state,
                      plan_sha256=runner.sha(OUT/'plan.json'),first_move_by_cpu=ready,free_gib=free_gib()))
            print('All six lanes confirmed',flush=True)
        finally:
            codes=[p.wait() for p in jobs]
        if any(codes):
            status(status='worker_failure',codes=codes)
            raise RuntimeError(codes)
    status(status='replaying',**job)
    verify()
if __name__=='__main__':main()

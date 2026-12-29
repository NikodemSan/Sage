"""Continue a fixed run interrupted after preflight but before the first launch."""
from pathlib import Path
import os,sys,time,subprocess
from contextlib import ExitStack
sys.path.insert(0,str(Path(__file__).resolve().parent/'match'))
from session import ROOT, OUT, ENG, LANES, FLAGS, child, read, commands, status, verify

def main():
    assert __debug__ and sys.version_info[:3]==(3,12,10) and Path.cwd()==ROOT
    assert ROOT.name=='match' and not (OUT/'launch.json').exists()
    assert not any((OUT/f'cpu{k}').exists() for k in LANES)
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
    print('Reused valid preflight, waiting for original host margin.',flush=True)
    end=time.monotonic()+150
    while free_gib()<=4.5 and time.monotonic()<end:time.sleep(3)
    available=free_gib()
    print('Available GiB',available,flush=True)
    assert available>4.5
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
if __name__=='__main__':main()

"""Single supervised run. Resume complete lanes only, never append duplicate samples."""
from build import R, manifest, read, sha, save
from measure import select, evaluate
import os, sys, subprocess, time

def ensure():
    assert manifest()==read(R/'inputs.json')

def group(lanes):
    ensure()
    jobs=[]
    start=time.perf_counter()
    with (R/'private-workers.log').open('a') as f:
        for kind,k in lanes:
            tag=kind+(f'-{k}' if kind=='grade' else '')
            if (R/(tag+'.jsonl.gz')).exists():continue
            jobs.append(subprocess.Popen([sys.executable,'-B','-u',str(R/'worker.py'),kind,str(k)],
                        cwd=R,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0),stdout=f,stderr=f))
        codes=[p.wait() for p in jobs]
    print(lanes[0][0],codes,round(time.perf_counter()-start,2),flush=True)
    assert not any(codes)
    ensure()

if __name__=='__main__':
    assert not (R/'results.json').exists()
    with (R/'running').open('x') as fp:fp.write(str(os.getpid()))
    try:
        group([('original',0),('observed',1)])
        eligible=select()
        print('eligible',len(eligible['indices']),eligible['losses'],flush=True)
        group([('grade',k) for k in range(6)])
        evaluate()
    finally:
        (R/'running').unlink()

from base import *
import itertools
def ticks():
    x=ctypes.c_ulonglong()
    assert ctypes.windll.kernel32.QueryThreadCycleTime(ctypes.c_void_p(-2),ctypes.byref(x))
    return x.value
def lane(i):
    pin(i);e,t=start('audit')
    import numpy as np
    cases=read(R.parent/'cases.json')
    order=list(itertools.permutations([0,1,8]))
    for j in range(i,48,6):
        c=cases[j];its=c['its']
        target=read(R.parent/f'raw/{j:03}.json')
        a=order[(i+j//6)%6]
        rows=[]
        for k in a+a[::-1]:
            e.sinfo=np.zeros(12,dtype=np.int64)
            assert prime(e,c)==target['prime']
            e.sinfo=np.pad(e.sinfo,(0,4+k))
            cpu=time.process_time_ns()
            tick=ticks()
            wall=time.perf_counter_ns()
            e.search(c['fen'],120000,120000,max_depth=len(its),allow_rescue=False)
            wall=time.perf_counter_ns()-wall
            tick=ticks()-tick
            cpu=time.process_time_ns()-cpu
            got=[{q:v[q] for q in its[0]} for v in e.last_info['iterations']]
            assert got==its and not e.sinfo[1] and e.sinfo[12]==target['counts'][0]
            assert e.sinfo[13:16].tolist()==[v*k for v in target['counts'][1:4]],(j,k,e.sinfo[13:16],target['counts'])
            rows.append(dict(k=k,cpu=cpu,tick=tick,wall=wall))
        save(R/f'raw/{j:03}.json',dict(id=j,cpu=CPUS[i],nodes=its[-1]['nodes'],counts=target['counts'],rows=rows))
        print(j,flush=True)
def child(i):
    with open(f'lane{i}.out','x') as f:subprocess.run([sys.executable,'-B',__file__,str(i)],stdout=f,stderr=f,check=True)
if __name__=='__main__':
    if len(sys.argv)==2:lane(int(sys.argv[1]))
    else:
        save(R/'freeze.json',{f:sha(R/f) for f in ['PLAN.md','setup.py','audit.py','base.py','build.json']})
        (R/'raw').mkdir()
        with concurrent.futures.ThreadPoolExecutor(6) as pool:list(pool.map(child,range(6)))

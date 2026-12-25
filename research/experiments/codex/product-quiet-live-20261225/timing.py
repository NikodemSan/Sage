"""Paired release pass. One active process per lane. Prepare caches before measuring."""
from resource_lane import pin
from build import R,CPUS,read,sha,verify,persist
from play import load, play
from concurrent.futures import ThreadPoolExecutor
import json
import sys
import subprocess
import contextlib
import time


def worker(kind,cpu):
    assert kind in ('base','trial')
    lane=pin(cpu,False)
    e,versions=load(kind)
    caps=read(R/('cap_'+kind+'.json'))
    cases=read(R/'cases.json')
    assert caps['meta']['versions']==versions
    # Touch pages and warm the loop before any measured root.
    e.new_game()
    assert e.search('rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1',100000,100000,max_depth=10)[2]==10
    print(json.dumps(dict(versions=versions,lane=lane,arm=kind)),flush=True)
    for line in sys.stdin:
        if line.strip()=='quit':
            break
        i=int(line)
        t=cases[i]
        rec=play(e,t,kind)
        a=caps['rows'][i]['result']['iterations']
        b=rec['result']['iterations']
        length=min(len(a),len(b))
        assert length>=1 and a[:length]==b[:length],(kind,i,length)
        rec['prefix']=length
        print(json.dumps(rec),flush=True)


@contextlib.contextmanager
def child(kind,cpu):
    p=subprocess.Popen([sys.executable,'-B',str(R/'timing.py'),'worker',kind,str(cpu)],
            stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True,creationflags=subprocess.CREATE_NO_WINDOW)
    try:
        header=json.loads(p.stdout.readline())
        assert header['lane']['cpu']==cpu and header['arm']==kind
        yield p,header
    finally:
        if p.poll() is None:
            p.stdin.write('quit\n')
            p.stdin.flush()
        assert p.wait(timeout=120)==0


def lane_run(cpu,lanes,dest):
    data=[]
    with child('base',cpu) as (a,ha),child('trial',cpu) as (b,hb):
        assert ha['versions']==hb['versions']
        persist(dest/('lane%d.json'%cpu),[ha,hb])
        index=lanes.index(cpu)
        for step,slot in enumerate(range(index,328,len(lanes))):
            trial_first=(step+index)%2
            arms=[('base',a),('trial',b)]
            if trial_first:
                arms.reverse()
            item=dict(slot=slot,first=arms[0][0],cpu=cpu)
            for name,p in arms:
                p.stdin.write(str(slot)+'\n')
                p.stdin.flush()
                item[name]=json.loads(p.stdout.readline())
            persist(dest/('%03d.json'%slot),item)
            data.append(item)
    return data


def run(attempt,n):
    assert 1<=attempt<=20 and n in (1,2,3,4,5,6)
    lock=verify()
    assert all((R/(k+'.json')).is_file() for k in ('decisions','rank-check','cap_base','cap_trial'))
    assert read(R/'decisions.json')['input']==lock
    for arm in ('base','trial'):
        assert (R/arm/'__numba_cache__').is_dir()
    dest=R/'work'/('timing%d'%attempt)
    dest.mkdir()
    lanes=CPUS[:n]
    src='play.py timing.py resource_lane.py cap_base.json cap_trial.json decisions.json'.split()
    meta=dict(lock=lock,lanes=lanes,sources={k:sha(R/k) for k in src},attempt=attempt)
    persist(dest/'meta.json',meta)
    start=time.perf_counter()
    with ThreadPoolExecutor(n) as pool:
        groups=list(pool.map(lambda cpu:lane_run(cpu,lanes,dest),lanes))
    elapsed=time.perf_counter()-start
    rows=sorted([r for group in groups for r in group],key=lambda r:r['slot'])
    assert [r['slot'] for r in rows]==list(range(328))
    info=[read(dest/('lane%d.json'%i)) for i in lanes]
    persist(R/('timing%d.json'%attempt),dict(meta=meta,workers=info,rows=rows,elapsed=elapsed))
    print('completed paired release pass',n,'lanes',len(rows),'pairs',elapsed,'seconds')


if __name__=='__main__':
    assert __debug__
    if sys.argv[1]=='worker':
        worker(sys.argv[2],int(sys.argv[3]))
    else:
        run(int(sys.argv[1]),int(sys.argv[2]))

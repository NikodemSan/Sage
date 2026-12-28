"""Same-history release checks, same core and opposite order on alternating roots."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from build import R, LIVE, OLD, ARMS, CPUS, verify, persist, sha, read
from resource_lane import pin
from play import load, cases, play
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
import subprocess
import json
import time



def worker(kind,cpu):
    lane=pin(cpu,False)
    e,v=load(kind)
    items=cases()
    e.new_game()
    import chess
    assert e.search(chess.STARTING_FEN,100000,100000,max_depth=10)[:3]==('e2e4',41,10)
    assert e.last_info['stats']['nodes']==14973
    print(json.dumps(dict(lane=lane,versions=v,arm=kind)),flush=True)
    for line in sys.stdin:
        if line.strip()=='quit':
            break
        rec=play(e,items[int(line)])
        print(json.dumps(rec),flush=True)


@contextmanager
def child(kind,cpu):
    p=subprocess.Popen([sys.executable,'-B',str(R/'timing.py'),'worker',kind,str(cpu)],
                       stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True,
                       creationflags=subprocess.CREATE_NO_WINDOW)
    try:
        header=json.loads(p.stdout.readline())
        assert header['arm']==kind and header['lane']['cpu']==cpu
        yield p,header
    finally:
        if p.poll() is None:
            try:
                p.stdin.write('quit\n')
                p.stdin.flush()
            except BrokenPipeError:
                pass
        assert p.wait(timeout=120)==0



import threading
def runlane(cpu,a_name,b_name,sync,previous):
    rows=[]
    with child(a_name,cpu) as (a,ha),child(b_name,cpu) as (b,hb):
        assert ha['versions']==hb['versions']
        i=CPUS.index(cpu)
        sync.wait(timeout=150)
        for j,slot in enumerate(range(i,328,len(CPUS))):
            arms=[(a_name,a),(b_name,b)]
            if (i+j)%2:arms.reverse()
            row=dict(slot=slot,cpu=cpu,first=arms[0][0])
            for name,engine in arms:
                engine.stdin.write(str(slot)+'\n')
                engine.stdin.flush()
                row[name]=json.loads(engine.stdout.readline())
                assert row[name]['result']==previous[slot]['base']['result'],(slot,name)
            rows.append(row)
    return [ha,hb],rows


def run(a,b):
    assert __debug__ and (a,b) in [('base','trial'),('frame','trial'),('packed','trial'),('base','frame')]
    lock=verify()
    assert sha(LIVE/'timing1.json')==OLD
    previous=read(LIVE/'timing1.json')['rows']
    assert [r['slot'] for r in previous]==list(range(328))
    first=read(R/'cold-base-12.json')
    for kind in [a,b]:
        cold=read(R/f'cold-{kind}-12.json')
        assert cold['input']==lock and cold['check']==['e2e4',41,10,14973]
        assert cold['consecutive']==first['consecutive'] and cold['environment']==first['environment']
        assert cold['under_30_s'] and max(cold['memory'].values())<2e9 and cold['runtime_bytes']<5e7
    label='timing-'+a+'-'+b
    dst=R/(label+'.json')
    assert not dst.exists()
    start=time.perf_counter()
    sync=threading.Barrier(len(CPUS))
    with ThreadPoolExecutor(len(CPUS)) as pool:
        parts=list(pool.map(lambda cpu:runlane(cpu,a,b,sync,previous),CPUS))
    elapsed=time.perf_counter()-start
    rows=sorted([r for headers,items in parts for r in items],key=lambda r:r['slot'])
    assert [r['slot'] for r in rows]==list(range(328))
    persist(dst,dict(lock=lock,control=a,trial=b,workers=[x[0] for x in parts],rows=rows,elapsed=elapsed))
    print(label,len(rows),round(elapsed,2),'s',flush=True)

if __name__=='__main__':
    if sys.argv[1]=='worker':worker(sys.argv[2],int(sys.argv[3]))
    else:run(*sys.argv[1:])

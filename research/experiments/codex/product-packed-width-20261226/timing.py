"""Same-history release checks, same core and opposite order on alternating roots."""
from build import R, LIVE, OLD, ARMS, CPUS, verify, persist, sha, read
from resource_lane import pin
from play import load, cases, play
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
import subprocess
import json
import sys
import time

VERSION=sys.version_info.minor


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
            p.stdin.write('quit\n')
            p.stdin.flush()
        assert p.wait(timeout=120)==0


def runlane(cpu, dest, previous):
    blocks=[]
    with child('base',cpu) as (a,ha), child('trial',cpu) as (b,hb):
        assert ha['versions']==hb['versions']
        persist(dest/f'lane-{cpu}.json',[ha,hb])
        i=CPUS.index(cpu)
        for j,slot in enumerate(range(i,328,len(CPUS))):
            arms=[('base',a),('trial',b)]
            if (i+j)%2:
                arms.reverse()
            row=dict(slot=slot,cpu=cpu,first=arms[0][0])
            for name,engine in arms:
                engine.stdin.write(str(slot)+'\n')
                engine.stdin.flush()
                row[name]=json.loads(engine.stdout.readline())
            persist(dest/f'{slot:03d}.json',row)
            assert row['base']['result']==row['trial']['result']==previous[slot]['base']['result'],slot
            blocks.append(row)
    return blocks


def run(tag):
    assert __debug__ and tag.isdigit() and 1<=int(tag)<=20
    lock=verify()
    assert sha(LIVE/'timing1.json')==OLD
    previous=read(LIVE/'timing1.json')['rows']
    assert [r['slot'] for r in previous]==list(range(328))
    dep=['timing.py','play.py','resource_lane.py','cold.py','oracle.py']
    oracle=None
    assert VERSION==14 and tag=='1'
    for version in (14,):
        for kind in ARMS:
            a=f'oracle-{kind}-{version}.json'
            c=f'cold-{kind}-{version}.json'
            test=read(R/a)
            if oracle is None:
                oracle=test['data']
            assert test['data']==oracle and test['lock']==lock
            assert all(sha(R/k)==h for k,h in test['scripts'].items())
            cold=read(R/c)
            assert cold['input']==lock and cold['check']==['e2e4',41,10,14973]
            assert cold['runtime_bytes']<50000000 and cold['under_30_s']
            dep.extend([a,c])
    label=f'timing-{VERSION}-{tag}'
    dest=R/'work'/label
    dest.mkdir(parents=True)
    meta=dict(lock=lock,previous=OLD,lanes=CPUS,protocol={k:sha(R/k) for k in dep},label=label)
    persist(dest/'meta.json',meta)
    start=time.perf_counter()
    with ThreadPoolExecutor(len(CPUS)) as pool:
        pieces=list(pool.map(lambda cpu:runlane(cpu,dest,previous), CPUS))
    secs=time.perf_counter()-start
    rows=sorted([r for part in pieces for r in part],key=lambda r:r['slot'])
    assert [r['slot'] for r in rows]==list(range(328))
    workers=[read(dest/f'lane-{cpu}.json') for cpu in CPUS]
    persist(R/(label+'.json'),dict(meta=meta,workers=workers,rows=rows,elapsed=secs))
    print(label,'verified paired roots',len(rows),'seconds',secs,flush=True)


if __name__=='__main__':
    if sys.argv[1]=='worker':
        worker(sys.argv[2],int(sys.argv[3]))
    else:
        run(sys.argv[1])

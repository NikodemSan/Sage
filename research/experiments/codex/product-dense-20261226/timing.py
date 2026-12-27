"""Run the locked three-way equal-search comparison, one Python runtime at a time."""
from build import R, ARMS, CPUS, LIVE, OLD, read, sha, verify, persist, put
from resource_lane import pin
from play import load, cases, play
from cold import memory
from itertools import permutations
import sys, time, subprocess, json, gzip, io

VERSION=sys.version_info.minor

def schedule():
    spec=read(R/'schedule.json')
    assert spec==[dict(cpu=cpu,order=list(order),slots=list(range(i,328,6)))
        for i,(cpu,order) in enumerate(zip(CPUS,permutations(ARMS)))]
    return spec

def precheck():
    lock=verify()
    assert sha(LIVE/'timing1.json')==OLD
    oracle=None
    deps={}
    for v in (12,14):
        for kind in ARMS:
            a=f'oracle-{kind}-{v}.json'
            c=f'cold-{kind}-{v}.json'
            t=read(R/a)
            if oracle is None:
                oracle=t['data']
            assert t['data']==oracle and t['lock']==lock and t['arm']==kind
            assert all(sha(R/k)==h for k,h in t['scripts'].items())
            r=read(R/c)
            assert r['input']==lock and r['script']==sha(R/'cold.py') and r['name']==kind
            assert t['versions']==r['environment'] and int(t['versions']['python'].split('.')[1])==v
            assert r['check']==['e2e4',41,10,14973]
            assert r['runtime_bytes']<50000000 and max(r['memory'].values())<2000000000
            if v==12 and kind=='dense':
                assert r['under_30_s'] and r['seconds']<30
            deps.update({a:sha(R/a),c:sha(R/c)})
    return dict(lock=lock,previous=OLD,proof=deps)

def worker(phase,i):
    task=schedule()[i]
    kind=task['order'][phase]
    lane=pin(task['cpu'],False)
    e,v=load(kind)
    items=cases()
    import chess
    e.new_game()
    assert e.search(chess.STARTING_FEN,100000,100000,max_depth=10)[:3]==('e2e4',41,10)
    assert e.last_info['stats']['nodes']==14973
    header=dict(lane=lane,versions=v,kind=kind,phase=phase,index=i)
    print(json.dumps(header),flush=True)
    assert sys.stdin.readline().strip()=='go'
    start=time.perf_counter_ns()
    rows=[]
    for slot in task['slots']:
        rows.append(dict(slot=slot,**play(e,items[slot])))
    finish=time.perf_counter_ns()
    persist(R/'work'/str(VERSION)/f'{phase}-{i}.json',dict(header=header,start=start,
            finish=finish,rows=rows,memory=memory()))

def phase_run(phase,dest,old,rows):
    spec=schedule()
    procs=[]
    try:
        for i in range(6):
            procs.append(subprocess.Popen([sys.executable,'-B','-u',__file__,'worker',str(phase),str(i)],
                stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True,creationflags=subprocess.CREATE_NO_WINDOW))
        heads=[json.loads(p.stdout.readline()) for p in procs]
        for i,h in enumerate(heads):
            assert h['kind']==spec[i]['order'][phase] and h['lane']['cpu']==CPUS[i]
            assert h['versions']==heads[0]['versions']
        for p in procs:
            p.stdin.write('go\n')
            p.stdin.flush()
        for p in procs:
            assert p.wait(timeout=900)==0
    finally:
        for p in procs:
            if p.poll() is None:
                p.terminate()
                p.wait(timeout=30)
    logs=[]
    for i in range(6):
        rec=read(dest/f'{phase}-{i}.json')
        assert rec['header']==heads[i] and max(rec['memory'].values())<2000000000
        values=rec.pop('rows')
        assert [r['slot'] for r in values]==spec[i]['slots']
        kind=heads[i]['kind']
        for r in values:
            j=r.pop('slot')
            assert r['result']==old[j]['base']['result'] and kind not in rows[j],(kind,j)
            rows[j][kind]=r
        logs.append(rec)
    return logs

def main():
    assert __debug__ and VERSION in (12,14)
    meta=precheck()
    dest=R/'work'/str(VERSION)
    dest.mkdir(parents=True)
    persist(dest/'meta.json',meta)
    old=read(LIVE/'timing1.json')['rows']
    assert [r['slot'] for r in old]==list(range(328))
    rows=[dict(slot=i,cpu=CPUS[i%6]) for i in range(328)]
    start=time.perf_counter()
    logs=[phase_run(phase,dest,old,rows) for phase in range(3)]
    elapsed=time.perf_counter()-start
    assert all(all(a in r for a in ARMS) for r in rows)
    assert precheck()==meta
    record=dict(meta=meta,version=VERSION,workers=logs,rows=rows,seconds=elapsed)
    buf=io.BytesIO()
    with gzip.GzipFile(filename='',fileobj=buf,mode='wb',mtime=0) as z:
        z.write((json.dumps(record,sort_keys=True,allow_nan=False,separators=(',',':'))+'\n').encode())
    put(R/f'timing-{VERSION}.json.gz',buf.getvalue())
    print(VERSION,'verified',len(rows),'roots x 3, seconds',elapsed,flush=True)

if __name__=='__main__':
    if len(sys.argv)>1 and sys.argv[1]=='worker':
        worker(int(sys.argv[2]),int(sys.argv[3]))
    else:
        main()

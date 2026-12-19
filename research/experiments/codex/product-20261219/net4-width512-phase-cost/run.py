import os, json, subprocess, sys, time,hashlib
from pathlib import Path
R=Path(__file__).resolve().parent
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def check():
    manifest=json.loads((R/'inputs.json').read_bytes())
    for f,h in manifest['hashes'].items():assert sha(R/f)==h,f
    head,*rows=map(json.loads,(R/'counter8-verified.jsonl').read_text().splitlines())
    assert len(rows)==48
    return [r['result'] for r in rows]
def jobs():
    for rep in range(6):
        for j in range(24):
            for worker in range(6):
                pair=worker//2
                i=3*((j+rep*5)%24)+pair
                cpu=pair*4+2*((worker%2+rep+i)%2)
                yield dict(worker=worker,arm='phase' if worker%2 else 'k8',i=i,rep=rep,cpu=cpu)
def run():
    os.chdir(R)
    ref=check()
    ref+=[None]*24
    schedule=list(jobs())
    seal={f:sha(R/f) for f in ['inputs.json','worker.py','run.py','PLAN.md','build.py','counter8-verified.jsonl']}
    with open('plan.json','x') as f:json.dump(dict(hashes=seal,schedule=schedule),f,indent=1)
    def get(p):
        line=p.stdout.readline()
        if not line:raise RuntimeError(('worker exited',p.poll()))
        return json.loads(line)
    workers=[]
    t=time.perf_counter()
    try:
        with open('timed.jsonl','x') as out:
            for i in range(6):
                arm=schedule[i]['arm']
                workers.append(subprocess.Popen([sys.executable,'-B','-u','-X','faulthandler','worker.py',arm,str(i*2)],
                    creationflags=subprocess.CREATE_NO_WINDOW,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=open(f'worker{i}.log','xb'),text=True))
            for i,p in enumerate(workers):
                head=get(p)
                assert head['warm']['result']==ref[0]
                assert head['meta']['sha']==sha(R/schedule[i]['arm']/'weights.npz')
                print(json.dumps(head),file=out,flush=True)
            print('Six independent warmed imports and first search verified',time.perf_counter()-t,flush=True)
            for offset in range(0,len(schedule),6):
                group=schedule[offset:offset+6]
                for p,task in zip(workers,group):
                    print(json.dumps(task),file=p.stdin,flush=True)
                for p,task in zip(workers,group):
                    row=get(p)
                    if ref[task['i']] is None:ref[task['i']]=row['result']
                    assert row['req']==task and row['arm']==task['arm'] and row['result']==ref[task['i']]
                    print(json.dumps(row),file=out,flush=True)
                if (offset+6)%144==0:print('Pass',group[0]['rep']+1,'seconds',round(time.perf_counter()-t,1),flush=True)
    finally:
        for p in workers:p.stdin.close()
        codes=[p.wait() for p in workers]
    assert codes==[0]*6
    print('Verified',len(schedule),'timings',sha(R/'timed.jsonl'))
if __name__=='__main__':run()

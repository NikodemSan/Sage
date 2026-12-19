import os, json, subprocess, sys, time,hashlib
from pathlib import Path
R=Path(__file__).resolve().parent
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def check():
    manifest=json.loads((R/'inputs.json').read_bytes())
    for f,h in manifest['hashes'].items():assert sha(R/f)==h,f
    ref=[]
    for k in (8,11):
        head,*rows=map(json.loads,(R/f'counter{k}-verified.jsonl').read_text().splitlines())
        assert head['meta']['sha']==sha(R/f'k{k}/weights.npz')
        assert head['checks']['legal']==23859
        assert len(rows)==48 and [x['result']['i'] for x in rows]==list(range(48))
        if k==8:
            ref=[x['result'] for x in rows];digest=head['digest']
        else:
            assert [x['result'] for x in rows]==ref and digest==head['digest']
    return ref
def jobs():
    for rep in range(6):
        for j in range(16):
            for worker in range(6):
                pair=worker//2
                i=3*((j+rep*5)%16)+pair
                cpu=pair*4+2*((worker%2+rep+i)%2)
                yield dict(worker=worker,arm='k11' if worker%2 else 'k8',i=i,rep=rep,cpu=cpu)
def run():
    os.chdir(R)
    ref=check()
    schedule=list(jobs())
    seal={f:sha(R/f) for f in ['inputs.json','worker.py','run.py','PLAN.md','probe.py','counter8-verified.jsonl','counter11-verified.jsonl']}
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
                    stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=open(f'worker{i}.log','xb'),text=True))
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
                    assert row['req']==task and row['arm']==task['arm'] and row['result']==ref[task['i']]
                    print(json.dumps(row),file=out,flush=True)
                if (offset+6)%96==0:print('Pass',group[0]['rep']+1,'seconds',round(time.perf_counter()-t,1),flush=True)
    finally:
        for p in workers:p.stdin.close()
        codes=[p.wait() for p in workers]
    assert codes==[0]*6
    print('Verified',len(schedule),'timings',sha(R/'timed.jsonl'))
if __name__=='__main__':run()

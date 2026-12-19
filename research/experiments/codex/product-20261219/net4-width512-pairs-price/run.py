from prepare import R,sha,arms
import subprocess,json,time,sys
p=json.loads((R/'plan.json').read_bytes())
for f,h in p['hashes'].items():assert sha(R/f)==h
ref,*rows=map(json.loads,(R/'counter8-verified.jsonl').read_text().splitlines())
def fetch(w):
    l=w.stdout.readline()
    if not l:raise RuntimeError(('worker exited',w.poll()))
    return json.loads(l)
start=time.monotonic()
workers=[]
try:
    with (R/'timed.jsonl').open('x') as f:
        for i,a in enumerate(arms):
            workers.append(subprocess.Popen([sys.executable,'-B','-u','-X','faulthandler','worker.py',a,str(i*2)],cwd=R,stdin=-1,stdout=-1,stderr=open(R/(a+'.log'),'xb'),text=True))
        for i,w in enumerate(workers):
            h=fetch(w)
            assert h['warm']['result']==rows[0]['result'] and h['checks']==ref['checks'] and h['digest']==ref['digest']
            assert h['meta']['sha']==sha(R/arms[i]/'weights.npz')
            print(json.dumps(h),file=f,flush=True)
        for j in range(6):
            for n in range(48):
                k=(n+7*j)%48
                for i,w in enumerate(workers):print(json.dumps(dict(rep=j,cpu=2*((i+j)%6),i=k)),file=w.stdin,flush=True)
                for i,w in enumerate(workers):
                    x=fetch(w)
                    assert x['result']==rows[k]['result'] and x['arm']==arms[i]
                    assert x['req']==dict(rep=j,cpu=2*((i+j)%6),i=k)
                    print(json.dumps(x),file=f,flush=True)
            print(j,round(time.monotonic()-start,1),flush=True)
finally:
    for w in workers:w.stdin.close()
    codes=[w.wait() for w in workers]
assert codes==[0]*6

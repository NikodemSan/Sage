"""Use two waiting workers pinned to one physical core. Only one searches at a time."""
import os,sys,json,time,subprocess,contextlib
from build import R,A,read,save,sha,lock
from verify import environment,run,compare
def roots():
    return [r for r in read(A/'roots.json') if r['group']=='A']
def worker(arm):
    d,meta=environment(arm)
    source=read(R/'probe.json')['rows']
    baseline=[p['base' if arm=='control' else 'active'] for p in source if p['base']['group']=='A']
    rows=roots()
    assert len(rows)==len(baseline)==48
    def go(i):
        out=run(d,rows[i],arm=='trial',False)
        compare(out,baseline[i])
        return {k:v for k,v in out.items() if k!='it'}
    go(0)
    print(json.dumps(meta),flush=True)
    for line in sys.stdin:
        print(json.dumps(go(int(line))),flush=True)
def summarize(rows,v):
    os.environ.update(OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1')
    import numpy as np
    p=np.zeros((2,3,48,2))
    for d in rows:
        k,j,i=int(d['trial']),d['rep'],d['pos']
        assert p[k,j,i,0]==0
        p[k,j,i]=d['ms'],d['nodes']
    assert np.all(p>0) and len(rows)==288
    def effect(a):
        ratio=a[1]/a[0]
        return np.stack([ratio[...,0]-1,ratio[...,1]-1,ratio[...,1]/ratio[...,0]-1],-1)
    rng=np.random.default_rng(181224)
    w=rng.multinomial(48,np.ones(48)/48,size=20000)
    boot=effect(w@p.sum(1))
    ci=np.percentile(boot,[2.5,97.5],axis=0).T.tolist()
    m=effect(p.sum((1,2)))
    labels=['elapsed','nodes','nps']
    gate=dict(nodes=bool(m[1]<=.10),elapsed=bool(m[0]<=.12),nps=bool(m[2]>=-.05),
              decisions=bool(v['summary']['A']['different']+v['summary']['B']['different']>0))
    return dict(totals_ms_nodes=p.sum((1,2)).tolist(),by_pass=effect(p.sum(2)).tolist(),
                metrics={k:dict(delta=float(m[i]),ci=ci[i]) for i,k in enumerate(labels)},gate=gate,passed=all(gate.values()))
def main():
    assert lock()==read(R/'lock.json')
    v=read(R/'verified.json')
    for f,h in v['hashes'].items():assert sha(R/f)==h
    arms=['control','trial']
    evidence=[]
    meta={}
    with contextlib.ExitStack() as stack:
        workers=[]
        for a in arms:
            w=stack.enter_context(subprocess.Popen([sys.executable,'-B','-u',__file__,a],stdin=subprocess.PIPE,stdout=subprocess.PIPE,
                                 text=True,creationflags=subprocess.CREATE_NO_WINDOW))
            workers.append(w)
            meta[a]=json.loads(w.stdout.readline())
            assert meta[a]['arm']==a and meta[a]['lock']==v['hashes']['lock.json']
        with (R/'timing.jsonl').open('x',encoding='utf8',newline='\n') as f:
            for rep in range(3):
                for i in range(48):
                    first=(i+rep)%2
                    for k in (first,first^1):
                        w=workers[k]
                        print(i,file=w.stdin,flush=True)
                        rec=json.loads(w.stdout.readline())
                        assert rec['group']=='A' and rec['ms']>0
                        row=dict(trial=k==1,rep=rep,pos=i,**rec)
                        evidence.append(row)
                        print(json.dumps(row),file=f,flush=True)
                print('finished',rep+1,flush=True)
        for w in workers:w.stdin.close()
        for w in workers:assert w.wait(timeout=40)==0
    assert lock()==read(R/'lock.json')
    s=summarize(evidence,v)
    save(R/'time.json',dict(**s,meta=meta,inputs={f:sha(R/f) for f in ['verified.json','timing.jsonl']}))
    print(s)
if __name__=='__main__':
    if len(sys.argv)>1:worker(sys.argv[1])
    else:main()

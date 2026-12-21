"""Reconstruct the matched predecision states once, preserving all pass and edge data."""
from runtime import local,CPUS,P,A,E,D,bind,sha,read,trace,old,start,compare,c
from snapshot import record
from collections import defaultdict,Counter
import os,sys,contextlib,copy,subprocess,msvcrt,shutil
RA=P/'raw'
CACHE=P/'states'
LOCK=P/'lock.json'
def label(i,k):return f'{i:03}-{k:03}'
@contextlib.contextmanager
def exclusive(p):
    with p.open('a+b') as f:
        f.seek(0)
        msvcrt.locking(f.fileno(),msvcrt.LK_NBLCK,1)
        try:yield
        finally:
            f.seek(0)
            msvcrt.locking(f.fileno(),msvcrt.LK_UNLCK,1)
def freeze():
    local.inputs()
    assert sha(P/'observer.json')=='d20181582b2d84783da396876629d31bfa4179f1b3985468b9432d395b4beb53'
    assert all(sha(E/f)==h for f,h in read(P/'observer.json')['files'].items())
    assert all(not (E/n).exists() for n in ('params.json','syzygy'))
    data=read(A/'extended.json')
    full=read(A/'replay-lock.json')['targets']
    picks=defaultdict(list)
    for row in data['prices']:
        i,k=row['round'],row['ply']
        assert k not in picks[str(i)] and not row['hard'] and not row['partial']
        assert full[str(i)][str(k)]['role']==row['role']
        picks[str(i)].append(k)
    assert sum(map(len,picks.values()))==124 and len(data['excluded'])==6
    costs={str(cpu):0 for cpu in CPUS}
    assign={str(cpu):[] for cpu in CPUS}
    games=read(A/'games.json')
    estimate={}
    for ii,ks in picks.items():
        g=games[int(ii)-1]
        assert g['round']==int(ii)
        seq=[d['nodes'] or 0 for d in g['timeline'] if d['arm']=='trial' and not d['tablebase'] and d['ply']<=max(ks)]
        estimate[ii]=[sum(seq),len(seq)]
    for i,(nodes,n) in sorted(estimate.items(),key=lambda item:-item[1][0]):
        who=min(costs,key=costs.get)
        assign[who].append(int(i))
        costs[who]+=nodes
    return dict(versions={p:sha(P/p) for p in ('PLAN.md','observer.json','runtime.py','snapshot.py','observe.py')},targets=dict(picks),
        excluded=data['excluded'],inputs=local.pins,assign=assign,costs=costs,estimate=estimate)
def ready(i,lock):
    done=RA/f'{i:03}.json'
    if not done.exists():return False
    r=read(done)
    assert r['lock']==lock and r['round']==i
    for key,t in r['traces'].items():
        assert sha(RA/(key+'.npz'))==t['sha']
        assert (CACHE/(key+'.arrays')).stat().st_size==t['state']['bytes']
    return True
def save_trace(name,passes):
    import numpy as np
    p=RA/(name+'.npz')
    x=np.concatenate([v for h,v in passes],axis=0)
    assert x.ndim==2 and x.shape[1]==36 and x.dtype==np.int32
    if not p.exists():
        tmp=p.with_suffix(f'.{os.getpid()}.part')
        with tmp.open('xb') as f:np.savez_compressed(f,rows=x)
        tmp.rename(p)
    with np.load(p,allow_pickle=False) as z:assert np.array_equal(z['rows'],x)
    return sha(p)
def replay(seed,g,pick,lock):
    i=g['round']
    e=copy.deepcopy(seed)
    h=old(i)
    result={}
    nodes,calls=0,0
    for d in g['timeline']:
        k=d['ply']
        if k>max(pick):break
        if d['arm']!='trial' or d['tablebase']:continue
        assert d['before_ms']>=100
        if k in pick:
            name=label(i,k)
            state=record(e,CACHE/(name+'.arrays'))
            x,passes=trace(e,d)
            compare(x,d,h[k])
            digest=save_trace(name,passes)
            result[name]=dict(sha=digest,ply=k,decision=x,state=state,passes=[v for v,_ in passes])
            del passes
        else:
            x=c.line(e,d)
            compare(x,d,h[k])
        nodes+=x['observed']['nodes']
        calls+=1
        e.push_own_move(e.last_move)
    assert len(result)==len(pick)
    return dict(round=i,lock=lock,traces=result,nodes=nodes,calls=calls,old=sha(c.resultfile(i)))
def lane(cpu):
    assert cpu in CPUS
    with exclusive(P/f'cpu{cpu}.lock'):
        lock=sha(LOCK)
        job=read(LOCK)
        assert job==freeze()
        seed,env=start(cpu)
        bind(RA/f'env{cpu}.json',env)
        games=read(A/'games.json')
        for i in job['assign'][str(cpu)]:
            if ready(i,lock):continue
            print(c.now(),'start',i,flush=True)
            res=replay(seed,games[i-1],job['targets'][str(i)],lock)
            assert [res['nodes'],res['calls']]==job['estimate'][str(i)]
            bind(RA/f'{i:03}.json',res)
            print(c.now(),'matched',i,res['calls'],res['nodes'],len(res['traces']),flush=True)
def main():
    with exclusive(P/'observe.lock'):
        assert not (P/'matched.json').exists()
        job=freeze()
        bind(LOCK,job)
        lock=sha(LOCK)
        for root in (RA,CACHE):root.mkdir(exist_ok=True)
        assert shutil.disk_usage(P).free>25000000000
        print(c.now(),'locked',lock,'histories',len(job['targets']),'nodes',sum(job['costs'].values()),flush=True)
        with contextlib.ExitStack() as stack:
            jobs=[]
            for cpu in CPUS:
                if all(ready(i,lock) for i in job['assign'][str(cpu)]):continue
                log=stack.enter_context((P/f'cpu{cpu}.log').open('a',encoding='utf8'))
                jobs.append(subprocess.Popen([sys.executable,'-B','-u',str(P/'observe.py'),str(cpu)],
                       stdout=log,stderr=log,creationflags=subprocess.CREATE_NO_WINDOW|subprocess.BELOW_NORMAL_PRIORITY_CLASS))
            codes=[x.wait() for x in jobs]
            print(c.now(),'exits',codes,flush=True)
            if any(codes):raise RuntimeError('review cpu logs')
        assert job==freeze() and lock==sha(LOCK)
        counts=Counter()
        for i in map(int,job['targets']):
            assert ready(i,lock)
            rec=read(RA/f'{i:03}.json')
            counts.update(calls=rec['calls'],nodes=rec['nodes'],positions=len(rec['traces']),
                passes=sum(len(k['passes']) for k in rec['traces'].values()),
                stages=sum(q['count'] for k in rec['traces'].values() for q in k['passes']),
                state_bytes=sum(k['state']['bytes'] for k in rec['traces'].values()))
        assert counts['positions']==124 and counts['nodes']==sum(job['costs'].values())
        assert all(read(RA/f'env{cpu}.json')==read(RA/'env0.json') for cpu in CPUS)
        bind(P/'matched.json',dict(lock=lock,counts=counts,files={p.name:sha(p) for p in sorted(RA.glob('*'))}))
        print(c.now(),'matched',counts,sha(P/'matched.json'),flush=True)
if __name__=='__main__':
    assert __debug__
    if len(sys.argv)==1:main()
    else:lane(int(sys.argv[1]))

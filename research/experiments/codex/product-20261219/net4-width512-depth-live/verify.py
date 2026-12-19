"""Check the exact rule and replay all fixed roots with independent state digests."""
import os,sys,time,ctypes,subprocess,hashlib,json
from build import R,A,Z,read,save,sha,lock
CPU=8
def environment(arm):
    assert arm in ('control','trial','probe')
    assert ctypes.windll.kernel32.SetProcessAffinityMask(ctypes.c_void_p(-1),1<<CPU)
    for key in list(os.environ):
        if key.startswith('SAGE_'):del os.environ[key]
    os.environ.update(SAGE_NUMBA_CACHE='0',NUMBA_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',MKL_NUM_THREADS='1')
    dest=Z if arm=='control' else R/arm
    sys.path.insert(0,str(dest))
    t=time.perf_counter()
    import numpy as np,numba,chess,zengine as ze,zsearch as zs
    assert PathOf(zs)==dest/'zsearch.py' and PathOf(ze)==dest/'zengine.py'
    assert zs.TT_SIZE==8388608 and not os.getenv('SAGE_PARAMS')
    return dest,dict(cpu=CPU,arm=arm,python=sys.version,numpy=np.__version__,numba=numba.__version__,chess=chess.__version__,params=zs.PARAMS,
        elapsed=time.perf_counter()-t,lock=sha(R/'lock.json'))
def PathOf(mod):
    from pathlib import Path
    return Path(mod.__file__).resolve()
def checksum(e):
    h=hashlib.sha256()
    for arr in [e.sinfo[:12],e.tt,*(getattr(e,k) for k in 'corr history cont killers caphist ss counter bd st hs undo acc mvbuf scbuf sbuf'.split())]:
        h.update(memoryview(arr))
    return h.hexdigest()
def run(dest,r,on,hashstate):
    import chess,zengine as ze
    group=r['group']
    e=ze.Engine(str(dest/'weights.npz'))
    assert e.tt.nbytes==128*1024**2
    e.tt.fill(0)
    b=chess.Board()
    for u in r['root']['moves']:
        e.set_position(b.fen())
        b.push_uci(u)
    fen=b.fen()
    assert b.is_valid() and fen==r['root']['fen']
    if dest.name=='probe':
        e.probe_cap=0 if group=='A' else 163840
        e.probe_on=int(on)
    else:
        assert group=='A' and on==(dest.name=='trial')
    start=time.perf_counter_ns()
    ret=e.search(fen,1000000,1000000,max_depth=15 if group=='A' else 64,allow_rescue=False)
    elapsed=time.perf_counter_ns()-start
    info=e.last_info
    it=[{k:v for k,v in y.items() if k!='ms'} for y in info['iterations']]
    assert b.parse_uci(ret[0]) and len(it)>0 and info['stats']['nodes']>0
    nodes=info['stats']['nodes']
    if group=='B':assert nodes==163840 and info['stats']['stop']==1,(group,r['i'],nodes)
    else:assert info['stats']['stop']==0
    record=dict(group=group,i=r['i'],nodes=nodes,ret=list(ret),it=it,ms=elapsed/1e6)
    if hashstate:record['state']=checksum(e)
    if dest.name=='probe':
        a,b,c,d=record['adjust']=list(map(int,e.sinfo[14:18]))
        assert a>=c and b>=d and (on or a+b+c+d==0)
    return record
def compare(got,ref):
    for k in 'group i nodes ret it state'.split():
        if k in got:assert got[k]==ref[k],(got['group'],got['i'],k,got[k],ref[k])
def decisions():
    from zsearch import scout_delta,SC_COUNTER
    import numpy as np
    assert SC_COUNTER==88000000
    sys.path.append(str(A))
    import policy
    tree=read(A/'fit.json')['tree']
    totals={}
    for g in ['A','B']:
        counts=np.zeros(3,dtype=int)
        for d in policy.panel(g):
            p=policy.action(d,tree)
            x=d['x']
            cmd=np.array([scout_delta(row[4],row[6],row[5],row[8],row[9]) for row in x])
            assert np.array_equal(cmd,np.array([0,-1,1])[p])
            depth=x[:,5]-x[:,6]+cmd
            assert np.all((depth>=1)&(depth<x[:,5]))
            counts+=np.bincount(p,minlength=3)
        totals[g]=counts.tolist()
    assert totals['A']==[45126,16700,9364] and totals['B']==[50298,21027,11723],totals
    return totals
def worker(arm):
    dest,meta=environment(arm)
    if arm=='trial':meta['decisions']=decisions()
    rows=read(A/'roots.json')
    if arm=='trial':
        earlier=read(R/'probe.json')['rows']
        rows=[r for r in rows if r['group']=='A']
    records=[]
    for r in rows:
        if arm=='probe':
            prior=read(A/'rows'/(r['group']+str(r['i']).zfill(3)+'.json'))
            a=run(dest,r,False,True)
            compare(a,dict(r,state=prior['state']))
        b=run(dest,r,True,True)
        if arm=='trial':
            compare(b,earlier[len(records)]['active'])
            records.append(b)
        else:
            records.append(dict(base=a,active=b))
        if len(records)%16==0:print(arm,len(records),flush=True)
    save(R/(arm+'.json'),dict(meta=meta,rows=records))
def main():
    assert lock()==read(R/'lock.json')
    for arm in ('probe','trial'):
        p=R/(arm+'.json')
        if not p.exists():subprocess.run([sys.executable,'-B','-u',__file__,arm],check=True,creationflags=subprocess.CREATE_NO_WINDOW)
        assert read(p)['meta']['lock']==sha(R/'lock.json')
    rows=read(R/'probe.json')['rows']
    assert len(rows)==120 and len(read(R/'trial.json')['rows'])==48
    result={}
    for g in ['A','B']:
        v=[(r['base'],r['active']) for r in rows if r['base']['group']==g]
        assert len(v)==(48 if g=='A' else 72)
        result[g]=dict(roots=len(v),original=sum(x['nodes'] for x,y in v),active=sum(y['nodes'] for x,y in v),
            sent_reduce=sum(y['adjust'][0] for x,y in v),sent_restore=sum(y['adjust'][1] for x,y in v),
            actual_reduce=sum(y['adjust'][2] for x,y in v),actual_restore=sum(y['adjust'][3] for x,y in v),
            different=sum(x['ret'][0]!=y['ret'][0] for x,y in v),scores=sum(x['ret'][1]!=y['ret'][1] for x,y in v))
        assert result[g]['actual_reduce']>0 and result[g]['actual_restore']>0
    assert read(R/'lock.json')==lock()
    report=dict(summary=result,hashes={f:sha(R/f) for f in ('lock.json','probe.json','trial.json')},decisions=read(R/'trial.json')['meta']['decisions'])
    save(R/'verified.json',report)
    print(report)
if __name__=='__main__':
    if len(sys.argv)>1:worker(sys.argv[1])
    else:main()

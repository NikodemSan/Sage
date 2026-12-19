"""Recover each archive control, run isolated scouts and verify invariants."""
import os,sys,ctypes,time,hashlib,subprocess,json
from make import R,D,sha,read,save,Path
def confirm():
    for fn,h in read(R/'inputs.json')['local'].items():assert sha(R/fn)==h,fn
def stem(t):return R/'rows'/(t['group']+str(t['i']).zfill(3))
def check(np,x):
    assert x.dtype==np.int64 and x.ndim==2 and x.shape[1]==64
    assert np.all((x[:,4]>=4)&(x[:,4]<=8)&(x[:,6]>0)&(x[:,6]<x[:,5])&(x[:,7]>1)&(np.abs(x[:,14])<=600))
    assert np.all((x[:,19]>=2)&(x[:,19]<=32))
    assert np.all(x[:,32]==1) and np.all(x[:,62:]==0)
    active=(x[:,21]==1)&(x[:,37]==0)
    for j,take in enumerate((x[:,5]-x[:,6]>=2,x[:,6]>=2,True,True)):
        assert np.array_equal(x[:,38+6*j],(active&take).astype('int64'))
    complete=(x[:,31]==0)&(x[:,37]==0)
    assert np.array_equal(x[complete,27:31],x[complete,33:37]),'control drift'
    for d in range(32,62,6):
        mask=x[:,d]!=0
        assert np.all(x[~mask,d:d+6]==0) and np.all(x[mask,d+2]<=x[mask,d+4])
    return int(complete.sum()),int(active.sum()),int(x[:,37:62:6].sum())
def lane(k):
    pid=ctypes.c_void_p(-1)
    assert ctypes.windll.kernel32.SetProcessAffinityMask(pid,1<<(6+4*k))
    assert ctypes.windll.kernel32.SetPriorityClass(pid,0x4000)
    for name in list(os.environ):
        if name.startswith('SAGE_'):del os.environ[name]
    os.environ.update(SAGE_NUMBA_CACHE='0',NUMBA_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',MKL_NUM_THREADS='1')
    sys.path.insert(0,str(D))
    import numpy as np,numba,chess,zengine,zsearch as zs
    assert Path(zs.__file__).resolve()==D/'zsearch.py' and zs.JBASE==16777216
    meta=dict(affinity=6+4*k,priority='below normal',python=sys.version,numpy=np.__version__,chess=chess.__version__,numba=numba.__version__,
              params=zs.PARAMS,tt_bits=zs.TT_BITS,manifest=sha(R/'inputs.json'))
    fn=R/f'env-{k}.json'
    if fn.exists():assert json.loads(json.dumps(meta))==read(fn)
    else:save(fn,meta)
    for no,t in enumerate(read(R/'roots.json')[k::2]):
        f=stem(t)
        if f.with_suffix('.json').exists():
            assert sha(f.with_suffix('.npz'))==read(f.with_suffix('.json'))['sha']
            continue
        rec=dict(group=t['group'],i=t['i'],nodes=t['nodes'],lane=k)
        for on in (0,1):
            start=time.monotonic()
            e=zengine.Engine(str(D/'weights.npz'))
            assert e.w1.shape[1]==512 and len(e.tt)==zs.JBASE+3000001
            e.tt.fill(0)
            b=chess.Board()
            for u in t['root']['moves']:
                e.set_position(b.fen())
                b.push_uci(u)
            assert t['root']['fen']==b.fen() and b.is_valid()
            e.probe_on=on
            e.probe_cap=0 if t['group']=='A' else 163840
            ret=e.search(b.fen(),1000000,1000000,max_depth=15 if t['group']=='A' else 64,allow_rescue=False)
            it=[{a:v for a,v in r.items() if a!='ms'} for r in e.last_info['iterations']]
            nodes=e.last_info['stats']['nodes']
            assert list(ret)==t['ret'] and it==t['it'] and nodes==t['nodes'],(k,t['group'],t['i'],on,ret,t['ret'],nodes,t['nodes'])
            assert e.tt[zs.JBASE]==0
            h=hashlib.sha256()
            for arr in [e.sinfo[:12],e.tt[:zs.JBASE],*(getattr(e,a) for a in 'corr history cont killers caphist ss counter bd st hs undo acc mvbuf scbuf sbuf'.split())]:
                h.update(memoryview(arr))
            if on==0:
                rec.update(state=h.hexdigest(),time_off=time.monotonic()-start)
                assert e.sinfo[14]==e.sinfo[15]==0
            else:
                assert h.hexdigest()==rec['state'],(k,t['group'],t['i'],'side effect')
                n=int(e.sinfo[15])
                x=e.sinfo[32:32+64*n].reshape(n,64)
                matched,active,capped=check(np,x)
                fp=f.with_suffix('.npz')
                with fp.open('xb') as out:np.savez_compressed(out,x=x)
                rec.update(eligible=int(e.sinfo[14]),sample=n,matched=matched,child=active,capped=capped,sha=sha(fp),time_on=time.monotonic()-start)
                save(f.with_suffix('.json'),rec)
                if no%10==0:print(k,no,n,round(rec['time_on'],2),flush=True)
            del e
def verify():
    import numpy as np
    items=[]
    for t in read(R/'roots.json'):
        f=stem(t)
        r=read(f.with_suffix('.json'))
        assert all(r[key]==t[key] for key in ('group','i','nodes'))
        assert sha(f.with_suffix('.npz'))==r['sha']
        with np.load(f.with_suffix('.npz'),allow_pickle=False) as z:
            x=z['x']
            assert len(x)==r['sample'] and check(np,x)==(r['matched'],r['child'],r['capped'])
        items.append(r)
    by={g:{j:sum(r[j] for r in items if r['group']==g) for j in 'nodes eligible sample matched child capped time_off time_on'.split()} for g in 'AB'}
    print(json.dumps(by),flush=True)
    return by
def main():
    confirm()
    assert not (R/'verified.json').exists()
    start=time.monotonic()
    with (R/'workers.log').open('a',encoding='utf8') as log:
        jobs=[subprocess.Popen([sys.executable,'-B','-u',__file__,str(k)],creationflags=subprocess.CREATE_NO_WINDOW,stdout=log,stderr=log) for k in (0,1)]
        codes=[p.wait() for p in jobs]
    print(codes,round(time.monotonic()-start,3))
    assert not any(codes),'see workers.log'
    confirm()
    save(R/'verified.json',verify())
if __name__=='__main__':
    if len(sys.argv)==1:main()
    else:lane(int(sys.argv[1]))

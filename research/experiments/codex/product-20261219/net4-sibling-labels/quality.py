"""One offline predeclared grading job. Independent processes, no game launch."""
from prefix import R,read,save,sha,Path
import os,sys,time,subprocess,json,ctypes,hashlib
Z=R.parent/'net4-width512-fast'/'fast'
SF=R.parent/'net4-search-scaling-inputs/stockfish/stockfish-windows-x86-64-avx2.exe'
OUT=R/'quality'
def lock():
    for fn,h in read(R/'selection.json')['files'].items():assert sha((R/fn).read_bytes())==h
    expected=read(Z.parent/'sha256.json')
    engine={name.split('/')[1]:h for name,h in expected.items() if name.startswith('fast/')}
    assert len(engine)==7 and engine['weights.npz']=='04384baf00ee8e6cd9b7362168939c95d9a13893fdc8fe68425a2a5cbdd01982'
    for name,h in engine.items():assert sha((Z/name).read_bytes())==h
    sf=sha(SF.read_bytes())
    assert sf=='c86215fa1977d53b82ed854540a4c7b025be4cd042276c85ba3de53fb9118911'
    return dict(source='5df4e2f5bfe9abeb8fe37f190eafb56ff0614f38 + T13',engine=engine,teacher=sf,python=sys.version,
                files={p:sha((R/p).read_bytes()) for p in ('selection.json','probes.json','prefix.py','quality.py','grade.py','LABEL-PLAN.md')})
def lane(k):
    pid=ctypes.c_void_p(-1)
    assert ctypes.windll.kernel32.SetProcessAffinityMask(pid,1<<(2*k))
    for key in list(os.environ):
        if key.startswith('SAGE_'):del os.environ[key]
    os.environ.update(SAGE_NUMBA_CACHE='0',NUMBA_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',MKL_NUM_THREADS='1')
    sys.path.insert(0,str(Z))
    import numpy as np,chess,chess.engine,numba,zengine,zboard as zb,zsearch as zs,zeval as ze
    assert Path(zs.__file__).resolve()==Z/'zsearch.py'
    def sage(fen):
        a=zengine.Engine(str(Z/'weights.npz'))
        assert a.w1.shape==(6145,512) and a.tt.nbytes==128*1024**2
        bd,st,_,_=zb.new_state()
        zb.set_fen(bd,st,fen)
        st[zb.ST_PLY]=0
        acc=np.zeros_like(a.acc)
        ze.nn_refresh(bd,acc,0,a.w1,a.b1)
        ev=int(ze.evaluate(bd,st,1,ze.TBL_MG,ze.TBL_EG,acc,0,a.w1,a.w2,a.b2))
        ret=a.search(fen,1000000,1000000,max_depth=10,allow_rescue=False)
        assert not a.last_info['stats']['stop'] and chess.Board(fen).parse_uci(ret[0]) and ret[2]<=10
        return dict(stm=ev,ret=ret,stats=a.last_info['stats'])
    with chess.engine.SimpleEngine.popen_uci(str(SF),creationflags=subprocess.CREATE_NO_WINDOW) as e:
        assert 'Stockfish 18' in e.id['name']
        e.configure({'Threads':1,'Hash':32})
        def ref(fen,n):
            b=chess.Board(fen)
            t=e.analyse(b,chess.engine.Limit(nodes=n),game=object())
            s=t['score'].relative
            assert t['nodes']>=n or s.is_mate() or b.is_game_over()
            pv=[m.uci() for m in t.get('pv',[])]
            for m in pv:b.push_uci(m)
            return dict(cp=s.score(mate_score=30000),mate=s.mate(),depth=t['depth'],nodes=t['nodes'],pv=pv)
        meta=OUT/f'env-{k}.json'
        env=dict(k=k,cpu=2*k,numpy=np.__version__,chess=chess.__version__,numba=numba.__version__,sf=e.id,tt=zs.TT_BITS,params=zs.PARAMS)
        if meta.exists():assert read(meta)==json.loads(json.dumps(env))
        else:save(meta,env)
        for row in read(R/'probes.json')[k::6]:
            i=row['i']
            p=OUT/f'{i:04d}.json'
            if p.exists():
                assert read(p)['input']==row
                continue
            result=[]
            for j in (0,1):
                fen=row['child'][j][0]
                assert chess.Board(fen).is_valid()
                result.append(dict(sage=sage(fen),lo=ref(fen,120000),hi=ref(fen,500000)))
            save(p,dict(input=row,result=result,lane=k))
            if i//6%64==0:print(k,i,flush=True)
def main():
    m=lock()
    if OUT.exists():
        assert read(OUT/'lock.json')==m and not (OUT/'ok.json').exists()
    else:
        OUT.mkdir()
        save(OUT/'lock.json',m)
    start=time.monotonic()
    with (OUT/'workers.log').open('a',encoding='utf8') as log:
        jobs=[subprocess.Popen([sys.executable,'-B','-u',__file__,str(k)],creationflags=subprocess.CREATE_NO_WINDOW,stdout=log,stderr=log) for k in range(6)]
        codes=[p.wait() for p in jobs]
    print(codes,round(time.monotonic()-start,3))
    assert not any(codes) and lock()==m
    files=sorted(OUT.glob('*.json'))
    assert len(files)==1543
    save(OUT/'ok.json',{p.name:sha(p.read_bytes()) for p in files})
if __name__=='__main__':
    if len(sys.argv)==1:main()
    else:lane(int(sys.argv[1]))

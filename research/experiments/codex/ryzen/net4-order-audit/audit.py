from base import *
def lane(i):
    pin(i)
    e,t=start('audit')
    import zsearch as zs,zboard as zb,numpy as np,numba,chess
    e.tt=np.zeros(zs.JBASE+3*500000+1,dtype=np.int64)
    cases=read(R/'cases.json')
    out=R/'raw'
    def digest():
        h=hashlib.sha256()
        for ar in (e.tt[:zs.JBASE],e.cont,e.history,e.caphist,e.counter,e.corr,e.killers,e.ss,e.sinfo[:12]):
            h.update(ar)
        return h.hexdigest()
    for j in range(i,len(cases),6):
        c=cases[j]
        f=out/f'{j:03}.npz'
        if f.exists():continue
        bs=chess.Board()
        for k,m in enumerate(c['moves']):
            assert bs.fen()==c['prefix'][k]
            bs.push_uci(m)
        assert bs.fen()==c['fen']
        for active in ([False,True] if j<6 else [True]):
            e.sinfo=np.zeros(12,dtype=np.int64)
            assert prime(e,c)==c['prime']
            if active:
                e.sinfo=np.pad(e.sinfo,(0,zs.REC+4000010-12))
            its=c['its']
            m,s,d=e.search(c['fen'],120000,120000,max_depth=len(its),allow_rescue=False)
            got=[{q:v[q] for q in its[0]} for v in e.last_info['iterations']]
            assert got==its and not e.sinfo[1] and d==len(its) and m==its[-1]['move'] and s==its[-1]['score_cp'],(j,got[-1],its[-1])
            assert e.st[zb.ST_PLY]==0 and e.hs[e.st[zb.ST_HISTLEN]]==zb.compute_hash(e.bd,e.st) and e.tt[zs.JBASE]==0
            if not active:ref=digest()
            elif j<6:assert ref==digest()
        n,b,g=map(int,e.sinfo[12:15])
        loops=e.sinfo[zs.REC:zs.REC+n*10].reshape(-1,10).astype(np.int32)
        probes=e.sinfo[32:32+b*100].reshape(-1,100)
        assert np.all(loops[:,3]<=its[-1]['nodes']) and np.all(loops[:,0]<=loops[:,3])
        with f.open('xb') as fp:
            np.savez_compressed(fp,loops=loops,probes=probes,eligible=g)
        save(out/f'{j:03}.json',dict(id=j,sha=sha(f),cpu=CPUS[i],its=got,prime=c['prime'],loops=n,samples=b,eligible=g,state=ref if j<6 else None,
             versions=[sys.version.split()[0],numba.__version__,np.__version__,chess.__version__]))
        print(j,n,b,g,flush=True)
def child(i):
    with open(f'lane{i}.out','a') as f:subprocess.run([sys.executable,'-B',__file__,str(i)],stdout=f,stderr=f,check=True)
if __name__=='__main__':
    if len(sys.argv)==2:lane(int(sys.argv[1]))
    else:
        (R/'raw').mkdir(exist_ok=True)
        with concurrent.futures.ThreadPoolExecutor(6) as pool:list(pool.map(child,range(6)))

from base import *
def lane(i):
    pin(i)
    e,t=start('audit')
    import zsearch as zs,zboard as zb,numpy as np,chess
    e.tt=np.zeros(zs.JBASE+3*500000+1,dtype=np.int64)
    cases=read(R/'cases.json')
    for j in range(i,len(cases),6):
        c=cases[j]
        bs=chess.Board()
        for k,m in enumerate(c['moves']):
            assert bs.fen()==c['prefix'][k]
            bs.push_uci(m)
        assert bs.fen()==c['fen']
        e.sinfo=np.zeros(12,dtype=np.int64)
        primes=prime(e,c)
        its=c['its']
        e.sinfo=np.pad(e.sinfo,(0,200000))
        m,s,d=e.search(c['fen'],120000,120000,max_depth=len(its),allow_rescue=False)
        got=[{q:v[q] for q in its[0]} for v in e.last_info['iterations']]
        assert got==its and not e.sinfo[1] and d==len(its) and m==its[-1]['move'] and s==its[-1]['score_cp'],(j,got[-1],its[-1])
        assert e.st[zb.ST_PLY]==0 and e.hs[e.st[zb.ST_HISTLEN]]==zb.compute_hash(e.bd,e.st) and e.tt[zs.JBASE]==0
        f=e.sinfo[32:32+14*e.sinfo[17]].reshape(-1,14)
        assert (f[:,5:8]==f[:,11:14]).all() and (f[:,7]>0).all() and (f[:,10]>0).all()
        save(R/f'raw/{j:03}.json',dict(id=j,its=got,prime=primes,counts=e.sinfo[12:18].tolist(),rows=f.tolist()))
        print(j,len(f),flush=True)
def child(i):
    with open(f'lane{i}.out','x') as f:subprocess.run([sys.executable,'-B',__file__,str(i)],stdout=f,stderr=f,check=True)
if __name__=='__main__':
    if len(sys.argv)==2:lane(int(sys.argv[1]))
    else:
        save(R/'freeze.json',{f:sha(R/f) for f in ['PLAN.md','setup.py','fork.txt','audit.py','base.py','cases.json','build.json']})
        (R/'raw').mkdir()
        with concurrent.futures.ThreadPoolExecutor(6) as pool:list(pool.map(child,range(6)))

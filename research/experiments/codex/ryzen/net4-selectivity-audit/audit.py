from base import *
A=R.parent/'net4-order-audit'
CASES=read(R/'cases.json')
def verify_position(e):
    import zboard as zb
    assert e.st[zb.ST_PLY]==0 and e.hs[e.st[zb.ST_HISTLEN]]==zb.compute_hash(e.bd,e.st)
def prefix(e,c):
    import numpy as np
    e.sinfo=np.zeros(12,dtype=np.int64)
    assert prime(e,c)==c['prime']
def lane(i):
    pin(i)
    e,t=start('audit')
    import numpy as np,zsearch as zs,numba,chess
    e.tt=np.zeros(zs.JBASE+3*500000+1,dtype=np.int64)
    hashes=read(A/'manifest.json')
    for j in range(i,144,6):
        c=CASES[j]
        dest=R/f'raw/{j:03}.npz'
        if dest.with_suffix('.json').exists():continue
        f=f'raw/{j:03}.npz'
        assert sha(A/f)==hashes[f]
        with np.load(A/f) as a:
            L=a['loops'];p=a['probes']
            p=p[p[:,9]>=2]
            L=L[(L[:,8]&3==0)&(L[:,4]>=1)&(L[:,4]<=5)&(L[:,1]>=0)]
            L=L[L[:,0].argsort()]
            link=L[np.searchsorted(L[:,0],p[:,0])]
            assert np.all(link[:,0]==p[:,0])
            p=p[link[:,5]==0];link=link[link[:,5]==0]
        assert len(set(p[:,0]))==len(p)
        prefix(e,c)
        e.sinfo=np.pad(e.sinfo,(0,401000+90*len(p)-12))
        e.sinfo[32+p[:,0]]=401000+90*np.arange(len(p))
        obs=e.sinfo[401000:].reshape(-1,90)
        obs[:,:4]=p[:,[7,1,8,6]]
        tr=obs[:,10:].reshape(-1,4,20)
        m=p[:,10:98].reshape(-1,4,22)
        valid=m[:,:,0]!=0
        tr[:,:,0]=m[:,:,0]
        tr[:,:,1]=valid&(m[:,:,20]>=0)
        its=c['its']
        e.search(c['fen'],120000,120000,max_depth=len(its),allow_rescue=False)
        got=[{q:v[q] for q in its[0]} for v in e.last_info['iterations']]
        assert got==its and not e.sinfo[1] and e.tt[zs.JBASE]==0
        verify_position(e)
        assert np.all(obs[:,4]==1) and np.all(obs[:,6]<0) and np.all(obs[:,7]==link[:,6]) and np.all(obs[:,8]==link[:,3])
        assert np.all(tr[:,:,2]==valid)
        assert np.all((tr[:,:,9]==3)[(tr[:,:,1]==1)|((tr[:,:,15]>=0)&valid)])
        natural=valid&(tr[:,:,3]==0)&(tr[:,:,10]==0)
        assert np.all(tr[:,:,12][natural]==tr[:,:,15][natural]) and np.all(tr[:,:,14][natural]==tr[:,:,18][natural])
        early=(tr[:,:,5]==link[:,1,None])&valid
        assert np.all(m[:,:,20][early]==tr[:,:,15][early]) and np.all(m[:,:,21][early]==tr[:,:,18][early])
        with dest.open('xb') as fp:np.savez_compressed(fp,p=p,link=link,obs=obs)
        save(dest.with_suffix('.json'),dict(id=j,sha=sha(dest),original=hashes[f],its=got,eligible=len(p),probes=int(valid.sum()),early=int(early.sum()),
             natural=int(natural.sum()),versions=[sys.version.split()[0],numba.__version__,np.__version__,chess.__version__]))
        print(j,len(p),valid.sum(),flush=True)
def run(cmd,name):
    def child(i):
        with open(R/f'{name}{i}.out','a') as f:subprocess.run([sys.executable,'-B',cmd,str(i)],stdout=f,stderr=f,check=True)
    with concurrent.futures.ThreadPoolExecutor(6) as pool:list(pool.map(child,range(6)))
if __name__=='__main__':
    if len(sys.argv)==2:lane(int(sys.argv[1]))
    else:
        assert sha(R/'cases.json')==read(A/'manifest.json')['cases.json']
        if not (R/'freeze.json').exists():
            save(R/'freeze.json',{f:sha(R/f) for f in ['PLAN.md','setup.py','slot.txt','audit.py','base.py','cases.json','build.json']})
        (R/'raw').mkdir(exist_ok=True)
        run(__file__,'audit')

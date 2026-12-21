"""Offline only. Run with the training interpreter and -B. No torch imports."""
from pathlib import Path
import sys,os,time,hashlib,json,random,subprocess,shutil,ctypes,msvcrt,contextlib,collections
R=Path(__file__).resolve().parent
D=R.parent
Q=D/'net4-product-pv-quality'
X=D/'net4-product-decisions/decisions.json'
F=R/'frames'
SEED=20122622
def sha(x):
    with x.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def read(x):return json.loads(x.read_bytes())
assert __debug__ and sys.version_info[:3]==(3,12,10)
assert sha(Q/'select_pv.py')=='e78a9ab24b4ceda993cc98f8955b18b3784cafb71a342f635c6bc91ea93fd447'
sys.path.insert(0,str(Q))
import select_pv as a
from select_pv import A,p,q,np,chess,pin,L,write
@contextlib.contextmanager
def single():
    with (R/'job.lock').open('a+b') as f:
        f.seek(0);msvcrt.locking(f.fileno(),msvcrt.LK_NBLCK,1)
        try:yield
        finally:f.seek(0);msvcrt.locking(f.fileno(),msvcrt.LK_UNLCK,1)
def pause():
    if (R/'pause.request').exists():raise SystemExit(60)
def memory(gb):
    import struct
    buf=ctypes.create_string_buffer(64)
    struct.pack_into('I',buf,0,64)
    assert ctypes.windll.kernel32.GlobalMemoryStatusEx(buf)
    available=struct.unpack_from('Q',buf,16)[0]
    assert available>int(gb*2**30) and shutil.disk_usage(R).free>5*2**30,(available,gb)
def pins():
    assert sha(R/'PLAN.md')=='76ff657f0f77255fc245d24320c612134795a2aabf7e94c0dcfae14743c44a32'
    assert sha(Q/'sha256.json')=='12e6196b0e5cf15683202418bf08cfd8ba2aa0db03be233c8cc27fb490a51bc6'
    assert sha(A/'manifest.json')=='8228ff691c5b74ca4f546bb3aee71741ba75c2f94a38cddc96aaa8b8cad78f7a'
    assert sha(A/'sources.json')==read(A/'manifest.json')['files']['sources.json']
    assert sha(X)=='1916f0ba6bca356c9c375dcc4fa7c01bd6198c9781c6f6ea423eaacb90108c9e'
    prior=read(Q/'sha256.json')
    for name in ('select_pv.py','probe.json','findings.json','verified.json','blocked.npy'):
        assert sha(Q/name)==prior[name]
    quality=read(Q/'findings.json')
    assert quality['eligible'] and len(quality['criteria'])==8 and all(quality['criteria'].values())
    x=read(A/'sources.json')
    samples=read(L/'sampled.json')['frames']
    assert len(x)==256 and len(samples)==16
    ranges=[]
    for r in x:
        h=r['archive'];k=h['start']
        assert k<=h['task']['target']<k+h['bytes']
        ranges.append((k,k+h['bytes']))
    ranges.extend((r['info']['start'],r['info']['start']+r['info']['bytes']) for r in samples)
    ranges.sort()
    assert all(v<=x1 for (_,v),(x1,_) in zip(ranges,ranges[1:]))
    assert len({r['plain'] for r in x}|{s['info']['plain'] for s in samples})==272
    assert [r['archive']['task']['i'] for r in x]==list(range(256))
    assert sum(r['counts']['complete'] for r in x)==31215132
    assert collections.Counter(r['archive']['task']['split'] for r in x)=={'holdout':16,'train':240}
    files=[R/'PLAN.md',R/'build.py',Q/'sha256.json',Q/'findings.json',Q/'select_pv.py',A/'manifest.json',A/'sources.json',
           L/'sampled.json',X,Path(p.__file__),Path(q.__file__)]
    return dict(hashes={y.relative_to(D).as_posix():sha(y) for y in files},
                python=sys.version,chess=chess.__version__,numpy=np.__version__,seed=SEED)
def parse(row,k):
    men=sum(c.isalpha() for c in row['fen'].split(None,1)[0])
    if men<21 or men>28+k:return
    return a.candidate(row,k)
def pack(t):
    b=chess.Board(t['fen'])
    assert b.is_valid() and not b.is_check()
    pcs=list(p.codes(b))
    assert 21<=len(pcs)<=28 and 0<=b.halfmove_clock<=6
    return pcs+[768]*(32-len(pcs))+[t['cp'],b.halfmove_clock,b.king(True)+256*b.king(False),int(not b.turn)]
def encode(x,i,j):
    k=x['plies']
    u,v=x['lines']
    ids=x['keys']
    assert len(set(ids))==len(ids)==1+2*k and min(ids)>0 and k in (2,4,6)
    assert 10<=u['cp']-v['cp']<=180 and 0<x['knodes']<2**32 and 18<=x['depth']<2**32
    return [pack(u),pack(v)],ids+[0]*(12-2*k),[i,j,k,int(u['tactical'] or v['tactical']),x['depth'],x['knodes']]
def audit(data,idx,meta):
    n=len(data)
    assert data.dtype==np.dtype('<i2') and data.shape==(n,2,36) and n>0
    assert idx.dtype==np.dtype('<u8') and idx.shape==(n,13)
    assert meta.dtype==np.dtype('<u4') and meta.shape==(n,6)
    y=np.arange(n)
    z=meta[:,2]
    assert np.isin(z,[2,4,6]).all() and (meta[:,3]<2).all() and (meta[:,4]>=18).all() and (meta[:,5]>=100).all()
    assert ((idx!=0)==(np.arange(13)[None,:]<=(z[:,None]*2))).all()
    assert np.min(np.diff(np.sort(np.where(idx==0,2**63+np.arange(13,dtype=np.uint64),idx)),axis=1))>0
    endpoint=p.packed_keys(data.reshape(-1,36)).reshape(-1,2)
    assert np.array_equal(endpoint,np.column_stack([idx[y,z],idx[y,z*2]]))
    assert np.all(data[:,0,35]==data[:,1,35])
    assert (np.abs(data[:,:,32])<=300).all() and np.all((data[:,:,33]>=0)&(data[:,:,33]<=z[:,None]))
    diff=data[:,0,32]-data[:,1,32]
    assert (diff>=10).all() and (diff<=180).all()
    pc=data[:,:,:32]
    counts=(pc!=768).sum(2)
    assert (counts>=21).all() and (counts<=28).all()
    assert ((pc[:,:,1:]>pc[:,:,:-1])|(pc[:,:,1:]==768)).all()
    for offset,king in ((320,data[:,:,34]&255),(704,data[:,:,34]>>8)):
        assert ((king>=0)&(king<64)).all()
        assert ((pc==king[:,:,None]+offset).sum(2)==1).all()
        assert ((pc//64==offset//64).sum(2)==1).all()
def preflight():
    plan=pins()
    allrows=read(Q/'probe.json')
    assert len(allrows)==1536
    for i in range(16):
        pause()
        f=L/f'ranges/frame{i}.zst'
        assert sha(f)==a.LOCK[f'ranges/frame{i}.zst']
        raw=p.decode(f.read_bytes()).split(b'\n')
        out=[]
        for r in allrows:
            if r['frame']!=i:continue
            n=r['line']
            answer=parse(json.loads(raw[n]),r['plies'])
            assert answer=={k:v for k,v in r.items() if k not in ('frame','id','line')}
            out.append(encode(answer,i,n))
        assert len(out)==96
        audit(*arrays(out))
    write(R/'lock.json',plan)
    print('Reproduced 1536 survey pairs, 272 disjoint frames. Input lock',sha(R/'lock.json'))
def arrays(out):
    x,y,z=zip(*out)
    return np.asarray(x,'<i2'),np.asarray(y,'<u8'),np.asarray(z,'<u4')
def lines(i,entry):
    buf=(A/f'frames/{i:03}.zst').read_bytes()
    assert p.digest(buf)==entry['archive']['sha256'] and len(buf)==entry['archive']['bytes']
    plain=p.decode(buf)
    assert p.digest(plain)==entry['plain'] and len(plain)==entry['plain_bytes']
    rows=plain.split(b'\n')
    assert len(rows)==entry['counts']['complete']+2
    return rows
def distances(n,i):
    ids=list(range(1,n+1))
    random.Random(SEED+i).shuffle(ids)
    d=bytearray(n+1)
    for j,x in enumerate(ids):d[x]=2*(1+j%3)
    return d
def worker(worker_id):
    pin(2*worker_id)
    assert 0<=worker_id<6 and pins()==read(R/'lock.json')
    lock=sha(R/'lock.json')
    for i,entry in enumerate(read(A/'sources.json')):
        if i%6!=worker_id:continue
        pause()
        data=F/f'{i:03}.npz';path=F/f'{i:03}.json'
        if path.exists():
            old=read(path)
            assert old['lock']==lock and old['sha']==sha(data) and old['frame']==i
            continue
        raw=lines(i,entry);n=len(raw)-2;ks=distances(n,i);out=[];errors=0
        for j in range(1,n+1):
            if not j%4096:pause()
            try:rec=parse(json.loads(raw[j]),ks[j])
            except (json.JSONDecodeError,UnicodeDecodeError):raise
            except ValueError:
                errors+=1
                continue
            if rec is None:continue
            out.append(encode(rec,i,j))
        del raw
        x,y,z=arrays(out)
        audit(x,y,z)
        assert np.all(z[1:,1]>z[:-1,1])
        p.atomic(data,lambda f:np.savez(f,rows=x,keys=y,source=z))
        write(path,dict(frame=i,split=entry['archive']['task']['split'],sha=sha(data),lock=lock,
                        records=n,candidates=len(x),parse_errors=errors,tactical=int(z[:,3].sum())))
        print(i,len(x),flush=True)
def run(action):
    assert action in ('start','resume') and not (R/'extraction.json').exists()
    memory(2.25)
    assert pins()==read(R/'lock.json')
    if action=='start':assert not F.exists()
    else:assert F.is_dir()
    F.mkdir(exist_ok=True)
    jobs=[];t=time.time()
    for k in range(6):
        with (R/f'worker{k}.log').open('ab') as f:
            jobs.append(subprocess.Popen([sys.executable,'-B',__file__,'worker',str(k)],cwd=R,stdout=f,
                stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW))
    codes=[j.wait() for j in jobs]
    assert not any(codes),codes
    info=[read(F/f'{i:03}.json') for i in range(256)]
    assert sum(r['records'] for r in info)==31215132
    lock=sha(R/'lock.json')
    assert all(r['frame']==i and r['lock']==lock and sha(F/f'{i:03}.npz')==r['sha'] for i,r in enumerate(info))
    write(R/'extraction.json',dict(lock=lock,frames=info))
    print('complete',sha(R/'extraction.json'),sum(r['candidates'] for r in info),int(time.time()-t))
if __name__=='__main__':
    pause()
    if sys.argv[1]=='worker':worker(int(sys.argv[2]))
    else:
        pin(11)
        with single():
            if sys.argv[1]=='check':preflight()
            else:run(sys.argv[1])

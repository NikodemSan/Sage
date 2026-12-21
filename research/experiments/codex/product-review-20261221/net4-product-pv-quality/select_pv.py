"""Select matched MultiPV continuations locally before any model runs."""
from pathlib import Path
import sys,os,ctypes,random,hashlib,json,collections,subprocess,time
R=Path(__file__).resolve().parent
D=R.parent
S=D/'net4-sibling-source'
L=D/'net4-sibling-labels'
A=S/'pilot'
sys.path.insert(0,str(S))
def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def read(p):return json.loads(p.read_bytes())
assert __debug__ and sha(S/'pairs.py')=='d66c65e0e98c9edb1f6c578d58234103e7c29f6fced126ff63b1eecfd1765e71'
assert sha(S/'quarantine.py')=='718503beeb39a5336146abac889a43264d816e30f4d228e6e50357056b6b312d'
assert sha(L/'format-sha256.json')=='e1a70b30d82f86fdeef9ead3d70e0ef3adbc7b4e9678a19637886bf16d6cedc8'
LOCK=read(L/'format-sha256.json')
for name in ('prefix.py','format.py','sample.py','sampled.json'):assert sha(L/name)==LOCK[name]
import pairs as p,quarantine as q
from pairs import np,chess
SEED=20122620
def pin(cpu):
    proc=ctypes.c_void_p(-1)
    assert ctypes.windll.kernel32.SetPriorityClass(proc,0x4000)
    assert ctypes.windll.kernel32.SetProcessAffinityMask(proc,1<<cpu)
def write(path,x):
    if path.exists():
        assert read(path)==x,path
    else:
        p.save(path,x)
def check_pause():
    if (R/'pause.request').exists():raise SystemExit(60)
def idkey(b):return p.key(p.codes(b),int(not b.turn))
def candidate(row,k):
    choices=[e for e in row['evals'] if len(e['pvs'])>=2]
    if not choices:return
    e=max(choices,key=lambda r:(r['depth'],r['knodes'],len(r['pvs'])))
    if e['depth']<18 or e['knodes']<100:return
    f,g=e['pvs'][:2]
    if any('cp' not in x or abs(x['cp'])>300 for x in (f,g)):return
    white=row['fen'].split()[1]=='w'
    sign=1 if white else -1
    if not 10<=sign*(f['cp']-g['cp'])<=180:return
    root=chess.Board(row['fen']+' 0 1')
    if not root.is_valid() or root.occupied.bit_count()<21:return
    paths=[];keys=[idkey(root)]
    for line in (f,g):
        b=root.copy(stack=False)
        u=line['line'].split()
        if len(u)<=k:return
        tactical=b.is_check()
        for move in u[:k]:
            m=b.parse_uci(move)
            if not m:return
            tactical=tactical or b.is_capture(m) or bool(m.promotion)
            b.push(m)
            tactical=tactical or b.is_check()
            keys.append(idkey(b))
        if b.is_check() or not (21<=b.occupied.bit_count()<=28) or not b.is_valid():return
        m=b.parse_uci(u[k])
        if not m or m.promotion or b.is_capture(m):return
        assert b.turn==white
        paths.append(dict(moves=u[:k],next=u[k],fen=b.fen(en_passant='fen'),cp=sign*line['cp'],tactical=tactical))
    if len(set(keys))!=len(keys) or paths[0]['moves'][0]==paths[1]['moves'][0]:return
    return dict(plies=k,fen=root.fen(en_passant='fen'),white=white,keys=keys,depth=e['depth'],knodes=e['knodes'],lines=paths)
def pool(i,blocked):
    target=R/f'frame{i:02d}.json'
    if target.exists():return
    file=f'ranges/frame{i}.zst'
    buf=(L/file).read_bytes()
    assert p.digest(buf)==LOCK[file]
    rows=p.decode(buf).split(b'\n')[1:-1]
    assert len(rows)==read(L/'sampled.json')['frames'][i]['counts']['complete']
    ids=list(range(len(rows)))
    random.Random(SEED+i).shuffle(ids)
    out=[];stats={}
    for j,k in enumerate((2,4,6)):
        records=[];counter=collections.Counter()
        for n in ids[j::3]:
            if not counter['seen']%1024:check_pause()
            counter['seen']+=1
            row=json.loads(rows[n])
            try:x=candidate(row,k)
            except ValueError:
                counter['invalid']+=1
                continue
            if x is None:continue
            if q.contains(blocked,np.array(x['keys'],dtype='<u8')).any():
                counter['blocked']+=1
                continue
            records.append(dict(frame=i,line=n+1,**x))
            if len(records)==64:break
        counter['accepted']=len(records)
        stats[str(k)]=dict(counter)
        out+=records
    write(target,dict(input=LOCK[file],records=out,stats=stats))
def lock():
    assert sha(A/'manifest.json')=='8228ff691c5b74ca4f546bb3aee71741ba75c2f94a38cddc96aaa8b8cad78f7a'
    assert sha(q.SCALE/'manifest.json')==q.MANIFEST
    files=[R/'select_pv.py',R/'PLAN.md',S/'quarantine.py',S/'pairs.py',L/'format-sha256.json',A/'manifest.json',
        q.SCALE/'manifest.json',L/'probes.json']
    for name,h in [('train.keys.npy','09d5ea017e53f1c810bf3cd07f5c8ef26aea99d89d8a15c0c1560e9f840e6d31'),
                   ('holdout.keys.npy','d6ba5db3f28d46afd10d51d7c057294e0b3c0c9f972f58e18c0801f0875a87e5'),
                   ('protected.keys.npy','5b5b6ecc72fe20ba7e59dab8a0190e02c29fbaf497a2009a09883f0e84afd8d6')]:
        assert sha(A/name)==h
        files.append(A/name)
    protected=np.load(A/'protected.keys.npy')
    assert len(protected)==278304 and sha(L/'probes.json')==q.LABELS
    assert q.contains(np.unique(protected),np.array([p.fen_key(f) for r in read(L/'probes.json')
        for f in (r['fen'],r['child'][0][0],r['child'][1][0])],'<u8')).all()
    arr=np.unique(np.concatenate([np.load(A/n).reshape(-1) for n in ('protected.keys.npy','train.keys.npy','holdout.keys.npy')]))
    out=R/'blocked.npy'
    if out.exists():assert np.array_equal(np.load(out),arr)
    else:p.save_array(out,arr)
    files.append(out)
    write(R/'lock.json',dict(seed=SEED,python=sys.version,chess=chess.__version__,numpy=np.__version__,
         files={f.relative_to(D).as_posix():sha(f) for f in files}))
def main():
    pin(11)
    lock()
    check_pause()
    def tasks():
        workers=[]
        with (R/'pool.log').open('ab') as log:
            for k in range(6):
                workers.append(subprocess.Popen([sys.executable,'-B',__file__,str(k)],cwd=R,stdout=log,stderr=subprocess.STDOUT,
                                    creationflags=subprocess.CREATE_NO_WINDOW))
            return [w.wait() for w in workers]
    codes=tasks()
    assert not any(codes),codes
    source=[R/f'frame{i:02d}.json' for i in range(16)]
    items=[row for f in source for row in read(f)['records']]
    assert len(items)==16*3*64,len(items)
    allkeys=np.array([u for row in items for u in row['keys']],dtype='<u8')
    assert not q.contains(np.load(R/'blocked.npy'),allkeys).any()
    print(len(items),'source records',len(allkeys),'keys',flush=True)
    hits,detail=q.previous(allkeys,R/'prior',q.key_index(),check_pause)
    previous=set(hits.tolist());used=set();counts=collections.Counter()
    result=[]
    for item in items:
        slot=(item['frame'],item['plies'])
        if counts[slot]>=32:continue
        if previous.intersection(item['keys']) or used.intersection(item['keys']):continue
        used.update(item['keys'])
        counts[slot]+=1
        result.append(dict(id=len(result),**item))
    assert len(counts)==48 and set(counts.values())=={32}
    assert len(result)==1536 and len(used)==1536*9
    write(R/'probe.json',result)
    write(R/'selected.json',dict(sha=sha(R/'probe.json'),parent=sha(R/'lock.json'),corpus=detail,count=len(result),
        distinct=len(used),files={p.name:sha(p) for p in source}))
    print(len(result),len(used),len(hits),sha(R/'selected.json'))
if __name__=='__main__':
    if len(sys.argv)==1:main()
    else:
        k=int(sys.argv[1])
        pin(2*k)
        assert 0<=k<=5
        a=np.load(R/'blocked.npy',mmap_mode='r')
        for i in range(k,16,6):pool(i,a)


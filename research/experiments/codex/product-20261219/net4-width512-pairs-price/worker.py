from pathlib import Path
import os,sys,json,time,ctypes,hashlib
R=Path(__file__).resolve().parent
arm=sys.argv[1]
count=arm.startswith('counter')
k=8
def pin(cpu):
    assert cpu in (0,2,4,6,8,10)
    assert ctypes.windll.kernel32.SetProcessAffinityMask(ctypes.c_void_p(-1),1<<cpu)
pin(int(sys.argv[2]))
os.environ.update(SAGE_NUMBA_CACHE='0',NUMBA_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1')
sys.path.insert(0,str(R/arm))
t=time.perf_counter()
import numpy as np,chess,numba
import zengine as eng, zeval as ze, zboard as zb
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
def region(s,k):return 2*(s//16)+(s%8//4)
def channels(acc,i):
    sl=acc[i,:,:512]
    if arm=='packed':return sl.view(np.int16)[:,:512].astype(np.int32)
    return sl
model=R/arm/'weights.npz'
e=eng.Engine(str(model))
e.tt.fill(0)
if count:e.acc=np.zeros((len(e.acc)+1,2,528),dtype=np.int32)
load=time.perf_counter()-t
assert ze.KING_REGION.tolist()==[region(s,k) for s in range(64)]
assert all(ze.region(s,k)==region(s,k) for s in range(64))
assert e.tt.nbytes==128*1024*1024 and e.w1.shape==(k*768+1+1488*int(arm!='base'),512)
with np.load(R/'base/weights.npz') as z:
    w=z['w1']
    for n in range(k):
        i=1 if n>=8 else n
        assert np.array_equal(e.w1[n*768:(n+1)*768],w[i*768:(i+1)*768])
    assert np.array_equal(w[-1],e.w1[-1])
    for key in ('b1','w2','b2'):
        assert np.array_equal(z[key],getattr(e,key))
roots=json.loads((R/'roots.json').read_bytes())
for item in roots:
    b=chess.Board()
    e.game_hashes=[]
    for u in item['moves']:
        e.set_position(b.fen())
        b.push_uci(u)
    assert item['fen']==b.fen()
    item['hist']=list(e.game_hashes)
refs=[json.loads(x) for x in (R/'pin.jsonl').read_text().splitlines()]
def search(i):
    root=roots[i]
    for name in ('tt','mvbuf','scbuf','killers','history','cont','caphist','counter','ss','sbuf','corr','sinfo','tinfo','acc'):
        getattr(e,name).fill(0)
    e.bd,e.st,e.undo,e.hs=zb.new_state()
    e.game_hashes=root['hist'].copy()
    e.last_info={};e.last_fen='';e.last_move=0;e.abort=False
    start=time.perf_counter_ns()
    ret=e.search(root['fen'],1000000,1000000,max_depth=15,allow_rescue=False)
    ns=time.perf_counter_ns()-start
    info=e.last_info
    it=[{a:b for a,b in row.items() if a!='ms'} for row in info['iterations']]
    assert len(it)==15 and it[-1]['depth']==15 and not info['stats']['stop']
    record=dict(i=i,fen=root['fen'],it=it,nodes=info['stats']['nodes'],ret=list(ret),stats=info['stats'])
    if i<24:
        for key in ('it','fen','nodes','ret'):
            assert record[key]==refs[i][key],(i,key,record[key],refs[i][key])
    row=dict(arm=arm,result=record,ns=ns)
    if count:
        counts=e.acc[-1,:,:14].sum(0).tolist()
        assert counts[0]>0 and counts[1]==sum(counts[3:])
        row['count']=counts
    if arm=='trace':row['counters']=e.acc[130:,0,522:525].sum(0).tolist()
    return row
def checks():
    from collections import Counter
    checks=Counter()
    digest=hashlib.sha256()
    def verify_board(bd,st):
        pawns=[0,0]
        pkey=0
        occ=[0,0,0,0]
        for i,j in enumerate(zb.SQ120):
            p=int(bd[j])
            if p:
                occ[2*int(p>6)+i//32]|=1<<(i%32)
                if p==1 or p==7:
                    pkey^=int(zb.Z_PIECE[p,j])
                    pawns[i//32]|=1<<(i%32)
        if arm!='base':assert pawns==[int(x)&0xffffffff for x in st[zb.ST_PAWNS:zb.ST_PAWNS+2]]
        assert (pkey&0x7fffffff)==int(st[zb.ST_PAWN_KEY])
        assert occ==[int(x)&0xffffffff for x in st[zb.ST_OCCUPANCY:zb.ST_OCCUPANCY+4]]
    fenlist=[r['fen'] for r in json.loads((R/'test.json').read_bytes())]
    assert len(fenlist)==837
    fenlist+=['r3k2r/8/8/8/8/8/8/R3K2R '+side+' KQkq - 0 1' for side in ('w','b')]
    fenlist+=['8/P6k/8/3pP3/8/8/6p1/K7 w - d6 0 40','3k4/8/8/8/8/8/8/3K4 w - - 0 1']
    bd,st,undo,hs=zb.new_state()
    acc=np.zeros_like(e.acc);ref=np.zeros_like(e.acc);buf=np.zeros(256,np.int32)
    def score(a,ply):
        return ze.evaluate(bd,st,1,ze.TBL_MG,ze.TBL_EG,a,ply,e.w1,e.w2,e.b2)
    for fen in fenlist:
        b=chess.Board(fen)
        assert b.is_valid()
        zb.set_fen(bd,st,fen);st[zb.ST_PLY]=0
        verify_board(bd,st)
        ze.nn_refresh(bd,acc,0,e.w1,e.b1)
        digest.update(f'{fen} {score(acc,0)}\n'.encode())
        digest.update(channels(acc,0).tobytes())
        checks['roots']+=1
        n=zb.gen_moves(bd,st,buf,False)
        legal={m.uci() for m in b.legal_moves}
        for m in buf[:n].tolist():
            ze.nn_push(bd,st,m,acc,0,e.w1)
            if not zb.make_move(bd,st,undo,hs,m):continue
            verify_board(bd,st)
            u=zb.move_to_uci(m)
            legal.remove(u)
            c=b.parse_uci(u)
            for side in range(2):ze.ensure(bd,acc,1,side,e.w1)
            ze.nn_refresh(bd,ref,0,e.w1,e.b1)
            assert np.array_equal(channels(ref,0),channels(acc,1)) and np.array_equal(ref[0,:,512:514],acc[1,:,512:514]),(fen,u)
            assert np.array_equal(ref[0,0,524:],acc[1,0,524:]) and np.array_equal(ref[0,1,524:526],acc[1,1,524:526])
            result=score(acc,1)
            assert result==score(ref,0),(fen,u)
            digest.update(f'{u} {result}\n'.encode())
            digest.update(channels(acc,1).tobytes())
            checks['legal']+=1
            checks['castle']+=b.is_castling(c)
            checks['ep']+=b.is_en_passant(c)
            checks['promotion']+=int(c.promotion is not None)
            checks['region_changes']+=int(np.any(acc[0,:,513]!=acc[1,:,513]))
            zb.unmake_move(bd,st,undo,m)
            verify_board(bd,st)
        assert not legal
    assert min(checks[a] for a in ('castle','promotion','ep','region_changes'))>0
    if arm=='pairs':
        assert not np.any(e.w1[6144:-1])
        if False:
            import oracle
            counts=oracle.check(zb,ze,e,fenlist)
            with (R/'oracle.json').open('x') as f:json.dump(counts,f,indent=1)
    return dict(digest=digest.hexdigest(),checks=checks)
def emit(x):print(json.dumps(x),flush=True)
meta=dict(arm=arm,load_s=load,sha=sha(model),python=sys.version.split()[0],numpy=np.__version__,numba=numba.__version__,chess=chess.__version__)
if count:
    emit(dict(meta=meta,**checks()))
    for i in range(len(roots)):emit(search(i))
else:
    validation=checks()
    reference=json.loads((R/'counter8-verified.jsonl').read_text().splitlines()[0])
    assert validation['digest']==reference['digest'] and validation['checks']==reference['checks']
    emit(dict(meta=meta,warm=search(0),**validation))
    for line in sys.stdin:
        req=json.loads(line)
        pin(req['cpu'])
        emit(dict(req=req,**search(req['i'])))

"""Two independent builds, then six independent leaf regrade lanes."""
from build import R, W, BASE, TRACE, INPUT, SF, TEACHER, clean, sha, read, save, emit
import subprocess, json, gzip, sys, os

def pack(p,rows):
    b=b''.join((json.dumps(row,allow_nan=False,sort_keys=True,separators=(',',':'))+'\n').encode() for row in rows)
    emit(p,gzip.compress(b,compresslevel=6,mtime=0))

def unpack(p):
    return [json.loads(s) for s in gzip.decompress(p.read_bytes()).splitlines()]

def observe(kind,k):
    clean(k)
    d=TRACE if kind=='observed' else BASE
    lock=read(R/'inputs.json')
    assert all(sha(d/n)==h for n,h in lock[kind].items())
    assert sha(INPUT/'probes.json')==lock['probes']
    sys.path.insert(0,str(d))
    import numpy as np, chess, numba, llvmlite
    import zboard as zb, zengine, zsearch as zs, zeval as ze
    for m in (zb,zengine,zs,ze):assert (d/(m.__name__+'.py')).samefile(m.__file__)
    a=zengine.Engine(str(d/'weights.npz'))
    assert a.w1.shape==(6145,1024) and a.mode==1 and a.tt.nbytes==128*1024**2
    env=dict(kind=kind,logical_cpu=2*k,python=sys.version,numpy=np.__version__,
             numba=numba.__version__,chess=chess.__version__,llvmlite=llvmlite.__version__,
             params=zs.PARAMS,corrections=zs.CORRECTIONS,tt=zs.TT_BITS,fast_legal=zs.FAST_LEGAL)
    save(R/(kind+'.json'),env)
    bd,st,_,_=zb.new_state()
    acc=np.zeros_like(a.acc)
    def static(fen):
        zb.set_fen(bd,st,fen)
        st[zb.ST_PLY]=0
        ze.nn_refresh(bd,acc,0,a.w1,a.b1)
        return int(ze.evaluate(bd,st,1,a.tbl_mg,a.tbl_eg,acc,0,a.w1,a.w2,a.b2))
    rows=[]
    for row in read(INPUT/'probes.json'):
        for j,(fen,y,m,reply) in enumerate(row['child']):
            p=chess.Board(row['fen'])
            p.push_uci(m)
            assert p.fen()==fen and p.is_valid() and p.parse_uci(reply)
            a.new_game()
            a.sinfo.fill(0)
            ret=a.search(fen,1000000,1000000,max_depth=2,allow_rescue=False)
            info=a.last_info
            assert p.parse_uci(ret[0]) and not info['stats']['stop'] and not info['fallback']
            it=[(r['depth'],r['move'],r['score_cp'],r['nodes']) for r in info['iterations']]
            out=dict(i=row['i'],j=j,fen=fen,static=static(fen),ret=ret,stats=info['stats'],
                     it=it,forced=info['forced_move'],sinfo=a.sinfo[:12].tolist())
            if not out['forced']:
                assert len(it)==2 and it[-1][1:3]==ret[:2] and ret[2]==2
            if kind=='observed' and not out['forced']:
                length,raw,stand,nq=map(int,a.sinfo[12:16])
                if length>=0:
                    assert 2<=length<=120 and 0<=nq<=length-2
                    moves=[zb.move_to_uci(int(u)) for u in a.sinfo[16:16+length][::-1]]
                    assert moves[0]==ret[0]
                    for u in moves:p.push_uci(u)
                    leaf=p.fen()
                    assert not p.is_check() and p.is_valid()
                    fresh=static(leaf)
                    assert raw==fresh and (-1)**length*stand==ret[1],(row['i'],j,ret,raw,stand,fresh,moves)
                    out['leaf']=dict(fen=leaf,raw=raw,corrected=stand,path=moves,nq=nq)
            rows.append(out)
    assert len(rows)==3072
    pack(R/(kind+'.jsonl.gz'),rows)

def grade(k):
    clean(k)
    import chess, chess.engine
    assert sha(SF)==TEACHER
    target=read(R/'eligible.json')
    obs=unpack(R/'observed.jsonl.gz')
    assert sha(R/'observed.jsonl.gz')==target['observed']
    rows=[]
    flags=subprocess.CREATE_NO_WINDOW if os.name=='nt' else 0
    with chess.engine.SimpleEngine.popen_uci(str(SF),creationflags=flags) as e:
        assert 'Stockfish 18' in e.id['name']
        e.configure({'Threads':1,'Hash':32})
        save(R/f'grade-{k}.json',dict(cpu=2*k,id=e.id,threads=1,hash_mib=32,chess=chess.__version__))
        def ref(fen,n):
            b=chess.Board(fen)
            a=e.analyse(b,chess.engine.Limit(nodes=n),game=object())
            s=a['score'].relative
            assert (a['nodes']>=n or s.is_mate()) and 'lowerbound' not in a and 'upperbound' not in a
            pv=[u.uci() for u in a.get('pv',[])]
            for u in pv:b.push_uci(u)
            return dict(cp=s.score(mate_score=30000),mate=s.mate(),depth=a['depth'],nodes=a['nodes'],pv=pv)
        for i in target['indices'][k::6]:
            for j in range(2):
                q=obs[2*i+j]
                assert q['i']==i and q['j']==j
                fen=q['leaf']['fen']
                rows.append(dict(i=i,j=j,fen=fen,lo=ref(fen,120000),hi=ref(fen,500000)))
    pack(R/f'grade-{k}.jsonl.gz',rows)

if __name__=='__main__':
    kind=sys.argv[1]
    k=int(sys.argv[2])
    if kind=='grade':grade(k)
    else:observe(kind,k)

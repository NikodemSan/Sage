import os,sys,tempfile,random
os.environ["NUMBA_CACHE_DIR"]=tempfile.mkdtemp()
d=os.path.abspath(sys.argv[1]); sys.path.insert(0,d); os.chdir(d)
import numpy as np, chess, zengine, zeval as ze, zboard as zb
E=zengine.Engine(os.path.join(d,'weights.npz'))
rng=random.Random(12345); out=[]
def ev(ply): return int(ze.evaluate(E.bd,E.st,1,E.tbl_mg,E.tbl_eg,E.acc,ply,E.w1,E.w2,E.b2))
for g in range(10):
    b=chess.Board(); E.new_game(); E.set_position(b.fen()); E.st[zb.ST_PLY]=0
    for ply in range(110):
        legal=list(b.legal_moves)
        if not legal: break
        # prefer captures sometimes to reach endgames
        caps=[m for m in legal if b.is_capture(m)]
        m=rng.choice(caps if caps and rng.random()<0.4 else legal)
        # find engine move code matching uci
        n=zb.gen_moves(E.bd,E.st,E.mvbuf[ply],False)
        code=[int(x) for x in E.mvbuf[ply,:n] if zb.move_to_uci(int(x))==m.uci()][0]
        ze.nn_push(E.bd,E.st,code,E.acc,ply,E.w1)
        assert zb.make_move(E.bd,E.st,E.undo,E.hs,code)
        b.push(m)
        inc=ev(ply+1)
        out.append((b.fen(),inc))
# refresh path for the same fens
res=[]
for fen,inc in out:
    E2=E; bd,st=E.bd.copy(),E.st.copy()
    tmp=zengine.Engine.__new__(zengine.Engine)
    zb.set_fen(E.bd,E.st,fen); ze.nn_refresh(E.bd,E.acc,0,E.w1,E.b1)
    res.append(f"{fen}\t{inc}\t{ev(0)}")
open(sys.argv[2],'w').write("\n".join(res))
print(len(res),"positions; incremental==refresh:",sum(1 for r in res if r.split('\t')[1]==r.split('\t')[2]))

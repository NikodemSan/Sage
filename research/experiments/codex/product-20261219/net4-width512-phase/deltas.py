"""Compare lazy updates after every legal single move against a new board refresh."""
from pathlib import Path
import sys,os
H=Path(__file__).resolve().parent

import chess,json,hashlib,numpy as np
os.environ['SAGE_NUMBA_CACHE']='0'
import zboard as zb, zeval as ze
from collections import Counter
weights=Path(sys.argv[1])
sha=hashlib.sha256(weights.read_bytes()).hexdigest()
assert len(sys.argv)==3
z=dict(np.load(weights,allow_pickle=False));w1=z['w1'];bias=z['b1']
assert w1.shape==(12289,512)
assert ze.KING_REGION.tolist()==[2*(i//16)+i%8//4 for i in range(64)]
head=np.ascontiguousarray(z['w2'],dtype=np.float64)
def score(a,i):
    return ze.evaluate(bd,st,1,ze.TBL_MG,ze.TBL_EG,a,i,w1,head,np.int32(z['b2']))
bd,st,undo,hs=zb.new_state()
acc=np.zeros((zb.MAX_PLY+2,2,528),np.int32)
ref=np.zeros_like(acc)
buf=np.zeros(256,np.int32)
counts=Counter()
cases=[r['fen'] for r in json.loads((H/'test.json').read_bytes())]
cases+=['r3k2r/8/8/8/8/8/8/R3K2R '+side+' KQkq - 0 1' for side in ('w','b')]
cases+=['8/P6k/8/3pP3/8/8/6p1/K7 w - d6 0 40','3k4/8/8/8/8/8/8/3K4 w - - 0 1']
for fen in cases:
    b=chess.Board(fen)
    assert b.is_valid(),fen
    zb.set_fen(bd,st,fen);st[zb.ST_PLY]=0
    ze.nn_refresh(bd,acc,0,w1,bias)
    n=zb.gen_moves(bd,st,buf,False)
    legal={m.uci() for m in b.legal_moves}
    for move in buf[:n]:
        m=int(move)
        ze.nn_push(bd,st,m,acc,0,w1)
        if not zb.make_move(bd,st,undo,hs,m):continue
        uci=zb.move_to_uci(m)
        legal.remove(uci)
        c=b.parse_uci(uci)
        for side in range(2):ze.ensure(bd,acc,1,side,w1)
        ze.nn_refresh(bd,ref,0,w1,bias)
        assert np.array_equal(ref[0,:,:514],acc[1,:,:514]),(fen,uci)
        assert np.array_equal(ref[0,0,524:],acc[1,0,524:]) and np.array_equal(ref[0,1,524:526],acc[1,1,524:526])
        assert score(acc,1)==score(ref,0)
        n0=len(b.piece_map())
        n1=n0-int(b.is_capture(c))
        assert np.all(acc[1,:,513]//8==int(n1<14))
        if n0==14 and n1==13:
            assert np.all(acc[1,:,514]==1)
            counts['switch']+=1
        counts['legal']+=1
        counts['castle']+=b.is_castling(c)
        counts['ep']+=b.is_en_passant(c)
        counts['promotion']+=int(c.promotion is not None)
        counts['region_change']+=int(np.any(acc[0,:,513]!=acc[1,:,513]))
        zb.unmake_move(bd,st,undo,m)
    assert not legal,(fen,legal)
assert all(counts[k]>0 for k in ('castle','promotion','region_change','ep'))
assert counts['switch']==92
result=dict(positions=len(cases),compared=counts,weights=sha)
Path(sys.argv[2]).write_text(json.dumps(result,indent=2))
print(result)

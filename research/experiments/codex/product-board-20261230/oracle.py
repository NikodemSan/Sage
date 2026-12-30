"""Fresh board sums, legal move updates and deferred chains on each player."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from resource_lane import pin
from build import R, MAIN, persist, sha, verify
from play import load, cases
from collections import Counter
import hashlib
import struct

EXTRA = [
    'r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 99 80',
    '4k3/8/8/3pP3/8/8/8/4K3 w - d6 0 70',
    '4k2r/6P1/8/8/8/8/8/4K3 w - - 0 80',
    '7k/8/6K1/8/5Q2/8/8/8 w - - 98 94',
    '6k1/8/8/5K2/8/4N3/3B4/8 w - - 36 82',
    '4k3/8/8/8/8/8/8/3K4 w - - 43 77'
]


def check(kind):
    assert __debug__
    lane=pin(8,False)
    e, versions=load(kind)
    import chess, zboard as z, zeval as ev, numpy as np
    w=e.w1
    heads=np.load(MAIN/'weights.npz')['w2'].astype(np.int64).reshape(8,1025)
    assert w.shape==(6145,1024)
    acc=np.zeros_like(e.acc)
    bd,st,undo,hs=z.new_state()
    buf=np.empty(256,np.int32)
    digest=hashlib.sha256()
    count=Counter()
    buckets=Counter()
    promo=Counter()

    def reset(b):
        assert b.is_valid()
        z.set_fen(bd,st,b.fen(en_passant='fen'))
        st[z.ST_PLY]=0
        st[z.ST_HISTLEN]=0
        hs[0]=z.compute_hash(bd,st)
        ev.nn_refresh(bd,acc,0,w,e.b1)

    import zsearch
    order=hashlib.sha256()
    buf2=np.empty(256,np.int32)
    temp=np.empty(128,np.int32)
    hybrid=kind not in ('base','late-core')
    swap=kind.endswith(('exchange','moves'))

    def masks(b):
        if hybrid:
            bb=st.view(np.uint64)
            assert int(bb[z.COLOUR])==b.occupied_co[chess.WHITE]
            assert int(bb[z.COLOUR+1])==b.occupied_co[chess.BLACK]
            for pt in range(1,7):
                assert int(bb[z.TYPE+pt])==b.pieces_mask(pt,True)|b.pieces_mask(pt,False)
        assert z.compute_hash(bd,st)==hs[st[z.ST_PLY]]
        count['masks_and_hash']+=1

    def compare(b):
        for side in (0,1):
            for sq in range(64):
                k=int(z.SQ120[sq])
                actual=z.attacked(st if hybrid else bd,k,side)
                assert bool(actual)==b.is_attacked_by(not side,sq),(b.fen(),side,sq)
                count['attacks']+=1
        for captures in (False,True):
            n=z.gen_moves(bd,st,buf2,captures)
            order.update(struct.pack('<I',n))
            order.update(buf2[:n].tobytes())
            count['lists']+=1
        for m in buf[:z.gen_moves(bd,st,buf,False)].tolist():
            before=bd.copy()
            prev=st.copy()
            for threshold in (-225,-90,-25,0,100,300):
                answer=zsearch.see_ge(bd,m,threshold,st if swap else temp)
                order.update(bytes([bool(answer)]))
                count['exchange']+=1
            assert np.array_equal(before,bd) and np.array_equal(prev,st)

    def validate(b,ply):
        masks(b)
        turn=int(not b.turn)
        assert st[z.ST_SIDE]==turn and st[z.ST_PLY]==ply
        assert st[z.ST_HALF]==b.halfmove_clock
        def score():
            return ev.evaluate(bd,st,1,ev.TBL_MG,ev.TBL_EG,acc,ply,w,e.w2,e.b2)
        actual=score()
        assert score()==actual
        features=[]
        for side in (0,1):
            # Compute relative features using python-chess, never the search indexer.
            oriented=b.mirror() if side else b
            king=oriented.king(chess.WHITE)
            region=king//16*2 + (king%8)//4
            ids=[(p.piece_type-1+6*int(not p.color))*64+sq for sq,p in oriented.piece_map().items()]
            rows=np.asarray(ids)+768*region
            full=w[-1]+np.sum(w[rows],axis=0,dtype=np.int64)
            raw=acc[ply,side]
            raw=raw.view(np.int16)
            assert np.array_equal(raw[:1024],full),(b.fen(),side,ply)
            assert acc[ply,side,1024]==1 and acc[ply,side,1025]==region
            features.append(full)
            digest.update(full.astype('<i4').tobytes())
            if not side:
                linear_ids=ids
        n=len(linear_ids)
        bucket=min(7,(n-2)//4)
        buckets[bucket]+=1
        phase=min(24,sum(int(ev.PHASE[i//64]) for i in linear_ids))
        linear=(int(ev.MG[linear_ids].sum())*phase+int(ev.EG[linear_ids].sum())*(24-phase))//24
        if turn:
            linear=-linear
        head=heads[bucket]
        a,c,b1,d=np.clip(np.concatenate([features[turn],features[turn^1]]),0,255).reshape(4,512)
        total=int((a*c) @ head[:512]+(b1*d) @ head[512:1024])+int(head[-1])*65025
        mat=sum(int(z.PIECE_VAL[i//64+1]) for i in linear_ids if i//64%6!=5)
        target=(linear+total*400//(65025*4096))*(208+mat//120)//256
        target-=target*b.halfmove_clock//212
        if n<=6 and ev.MOPUP_ENABLED:
            target+=ev.mop_up_term(bd,st,acc,ply,1024,n)
        target=max(-20000,min(20000,target))
        assert target==actual,(b.fen(),target,actual)
        digest.update(struct.pack('<iq',actual,total))
        count['positions']+=1
        return actual

    histories=cases()
    roots=[chess.Board(r['fen']) for r in histories]
    for fen in EXTRA:
        b=chess.Board(fen)
        roots.extend((b,b.mirror()))
    for b in roots:
        reset(b)
        orig=validate(b,0)
        compare(b)
        init=st.copy()
        board=bd.copy()
        left=set(b.legal_moves)
        n=z.gen_moves(bd,st,buf,False)
        for m in buf[:n].tolist():
            p=int(bd[m&z.M_FROM])
            if 'late' not in kind:ev.nn_push(bd,st,m,acc,0,w)
            if z.make_move(bd,st,undo,hs,m):
                if 'late' in kind:ev.nn_commit(p,int(undo[0,0]),m,acc,0,w)
                mv=b.parse_uci(z.move_to_uci(m))
                left.remove(mv)
                count['captures']+=int(b.is_capture(mv))
                count['ep']+=int(b.is_en_passant(mv))
                count['castle']+=int(b.is_castling(mv))
                if mv.promotion:
                    promo[mv.promotion]+=1
                count['king_region_change']+=int(np.any(acc[0,:,1025]!=acc[1,:,1025]))
                b.push(mv)
                validate(b,1)
                assert bool(z.attacked(st if hybrid else bd,int(st[z.ST_KSQ_W+int(not b.turn)]),int(b.turn)))==b.is_check()
                count['child_checks']+=1
                b.pop()
                z.unmake_move(bd,st,undo,m)
                count['updates']+=1
            assert np.array_equal(st,init) and np.array_equal(bd,board)
        assert not left
        assert validate(b,0)==orig
    # Lazily skip up to 11 plies before demanding a score. Include changes of king region.
    for r in histories:
        b=chess.Board()
        path=r['history']
        first=max(0,len(path)-33)
        for u in path[:first]:
            b.push_uci(u)
        reset(b)
        for i,u in enumerate(path[first:]):
            n=z.gen_moves(bd,st,buf,False)
            m,=[int(m) for m in buf[:n] if z.move_to_uci(m)==u]
            ev.nn_push(bd,st,m,acc,i,w)
            assert z.make_move(bd,st,undo,hs,m)
            b.push_uci(u)
            if (i+1)%11==0 or i+1==len(path)-first:
                validate(b,i+1)
                count['chains']+=1
            count['chain_plies']+=1
        assert b.fen()==r['fen']
    assert set(promo)=={2,3,4,5} and set(buckets)==set(range(8))
    # Removing two pawns with en passant can leave a rook attack.
    for board in [chess.Board('4k3/8/8/r4pPK/8/8/8/8 w - f6 0 81'),
                  chess.Board('k3r3/8/8/3pP3/8/8/8/4K3 w - d6 0 82')]:
        for b in (board,board.mirror()):
            reset(b)
            masks(b)
            compare(b)
            init=st.copy()
            original=bd.copy()
            ep,=[int(m) for m in buf[:z.gen_moves(bd,st,buf,False)] if m&z.F_EP]
            assert not z.make_move(bd,st,undo,hs,ep)
            assert np.array_equal(init,st) and np.array_equal(original,bd)
            count['rejected_ep']+=1
    assert min(count.values())>0
    body=dict(roots=len(roots),count=count,buckets=buckets,promotions=promo,digest=digest.hexdigest(),lists_and_see=order.hexdigest())
    tag='oracle-'+kind+'-'+str(sys.version_info.minor)+'.json'
    persist(R/tag,dict(lock=verify(),arm=kind,lane=lane,versions=versions,data=body,
            scripts={f:sha(R/f) for f in ('play.py','oracle.py','resource_lane.py')}))
    print(tag,body)


if __name__=='__main__':
    check(sys.argv[1])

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
    '7k/2n1b3/5n2/3pP3/2N1B3/8/8/K7 w - d6 0 70',
    '7k/8/3n4/2P1P3/8/8/8/K7 w - - 0 42',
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
    assert kind in ('contact','late','both','joined') and e.w1.shape==(18433,1024)
    # Never let duplicated network rows conceal an incorrect state update.
    w=np.random.default_rng(29122675).integers(-12,13,size=e.w1.shape,dtype=np.int16)
    packed=e.w2.dtype==np.int16
    traffic=Counter()
    states=Counter()
    heads=np.load(MAIN/'weights.npz')['w2'].astype(np.int64).reshape(8,1025)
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

    def validate(b,ply):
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
            rows=[]
            for pid in ids:
                sq=pid%64
                status=tuple(bool(oriented.attackers_mask(c,sq)&oriented.pawns) for c in [chess.WHITE,chess.BLACK])
                key=int(status[0])+2*int(status[1])
                states[key]+=1
                # Enumerate the valid rank groups, independently of the mailbox code.
                ranks=range(2 if status[0] else 0,6 if status[1] else 8)
                assert sq//8 in ranks
                slot=[0,64,112,160][key]+ranks.index(sq//8)*8+sq%8
                rows.append(2304*region+(pid//64)*192+slot)
            full=w[-1]+np.sum(w[rows],axis=0,dtype=np.int64)
            raw=acc[ply,side]
            if packed:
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
        init=st.copy()
        board=bd.copy()
        left=set(b.legal_moves)
        n=z.gen_moves(bd,st,buf,False)
        for m in buf[:n].tolist():
            p=bd[m&z.M_FROM]
            ev.nn_push(bd,st,m,acc,0,w)
            if z.make_move(bd,st,undo,hs,m):
                if hasattr(ev,'nn_commit'):
                    before=acc[1,:,1024:].copy()
                    ev.nn_commit(bd,p,undo[0,0],m,acc,0,w,1)
                    assert np.array_equal(before,acc[1,:,1024:]),(b.fen(),z.move_to_uci(m))
                a,y=[int(x)>>3 for x in acc[1,:,1027]]
                assert a==y and 0<=a<=6
                traffic[a]+=1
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
            p=bd[m&z.M_FROM]
            ev.nn_push(bd,st,m,acc,i,w)
            assert z.make_move(bd,st,undo,hs,m)
            if hasattr(ev,'nn_commit'):
                before=acc[i+1,:,1024:].copy()
                ev.nn_commit(bd,p,undo[i,0],m,acc,i,w,1)
                assert np.array_equal(before,acc[i+1,:,1024:]),(b.fen(),u)
            b.push_uci(u)
            if (i+1)%11==0 or i+1==len(path)-first:
                validate(b,i+1)
                count['chains']+=1
            count['chain_plies']+=1
        assert b.fen()==r['fen']
    assert set(promo)=={2,3,4,5} and set(buckets)==set(range(8))
    assert min(count.values())>0
    assert set(states)=={0,1,2,3} and traffic[5]>=2
    assert digest.hexdigest()=='9a17e3dd0b452f10368e7c3b2073418317f71c272f34e897344b344474ddab52'
    body=dict(stationary_updates=traffic,states=states,random_seed=29122675,roots=len(roots),count=count,buckets=buckets,promotions=promo,digest=digest.hexdigest())
    tag='oracle-'+kind+'-'+str(sys.version_info.minor)+'.json'
    persist(R/tag,dict(lock=verify(),arm=kind,lane=lane,versions=versions,data=body,
            scripts={f:sha(R/f) for f in ('play.py','oracle.py','resource_lane.py')}))
    print(tag,body)


if __name__=='__main__':
    check(sys.argv[1])

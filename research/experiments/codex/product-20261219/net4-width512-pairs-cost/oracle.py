"""Independent integer evaluation and cache checker using python-chess."""
import itertools
import numpy as np
import chess

def check(zb,ze,e,fenlist,use_noise=True):
    # Direct ordering from all legal pawn tuples. Independent of the index generation in zeval.
    keys=[(c,s) for c in (True,False) for s in range(8,56)]
    edges=[(x,y) for x,y in itertools.combinations(keys,2) if x[1]!=y[1] and abs(x[1]%8-y[1]%8)<2]
    index={frozenset(pair):6144+i for i,pair in enumerate(edges)}
    assert len(index)==1488
    for i,ab in enumerate(edges):
        m,n=[keys.index(q) for q in ab]
        flipped=frozenset((not c,chess.square_mirror(s)) for c,s in ab)
        assert ze.PIDS[m,n]==6144+i and ze.OPIDS[n,m]==index[flipped]
    bd,st,u,hs=zb.new_state()
    acc=np.zeros_like(e.acc)
    buf=np.empty(256,np.int32)
    w=e.w1.copy()
    if use_noise:
        w[6144:-1,:256]=np.random.default_rng(171217).integers(-7,8,(1488,256),dtype=np.int16)
    assert w.shape==(7633,512) and not np.any(w[6144:-1,256:])
    readout=e.w2.reshape(8,-1).astype(np.int64)
    assert readout.shape==(8,1025)
    tally=dict(queries=0,changed=0,edges=0,forced=0,ep=0,promotions=0,castling=0,pawn_capture=0)
    def verify(b,ply):
        orig=st[zb.ST_PAWN_KEY]
        colour=0 if b.turn else 1
        assert colour==st[zb.ST_SIDE]
        wp=int(b.pieces(chess.PAWN,True));bp=int(b.pieces(chess.PAWN,False))
        assert (wp|bp)==(int(st[zb.ST_PAWNS])&0xffffffff)|((int(st[zb.ST_PAWNS+1])&0xffffffff)<<32)
        # Force direct-index collisions between consecutive distinct structures.
        force=(tally['queries']%4)!=0
        if force:st[zb.ST_PAWN_KEY]=13
        slot=int(st[zb.ST_PAWN_KEY])&(ze.CACHE_SIZE-1)
        row=ze.CACHE_BEGIN+slot//2
        off=slot%2*256
        s=ze.evaluate(bd,st,1,ze.TBL_MG,ze.TBL_EG,acc,ply,w,e.w2,e.b2)
        assert s==ze.evaluate(bd,st,1,ze.TBL_MG,ze.TBL_EG,acc,ply,w,e.w2,e.b2)
        p=b.piece_map()
        ids=[64*(v.piece_type-1+6*int(not v.color))+i for i,v in p.items()]
        norm=acc[ply,:,:512].astype(np.int64)
        naive=norm.copy()
        for perspective in (0,1):
            oriented=b.mirror() if perspective else b
            ksq=oriented.king(True)
            k=ksq//16*2+ksq%8//4
            features=[768*k+64*(v.piece_type-1+6*int(not v.color))+i for i,v in oriented.piece_map().items()]
            assert np.array_equal(norm[perspective],w[-1]+w[features].sum(0,dtype=np.int64))
            pawns=[(c,t) for c in (True,False) for t in oriented.pieces(chess.PAWN,c)]
            rows=[index[frozenset((a,z))] for a,z in itertools.combinations(pawns,2) if abs(a[1]%8-z[1]%8)<=1]
            diff=w[rows,:256].sum(0,dtype=np.int64)
            assert np.array_equal(acc[row,perspective,off:off+256],diff),(b.fen(),rows)
            norm[perspective,:256]+=diff
            tally['edges']+=len(rows)
        taper=min(24,sum(int(ze.PHASE[a//64]) for a in ids))
        linear=(int(ze.MG[ids].sum())*taper+int(ze.EG[ids].sum())*(24-taper))//24
        if colour:linear=-linear
        head=readout[min(7,(len(ids)-2)//4)]
        mat=sum(int(zb.PIECE_VAL[a//64+1]) for a in ids if (a//64)%6!=5)
        def read(v):
            x=np.concatenate([v[colour],v[colour^1]])
            total=int(np.dot(np.clip(x,0,255)**2,head[:-1]))+int(head[-1])*255**2
            g=(linear+total*400//(255**2*4096))*(208+mat//120)//256
            g-=g*b.halfmove_clock//212
            if len(ids)<=6 and ze.MOPUP_ENABLED:g+=ze.mop_up_term(bd,st,acc,ply,512,len(ids))
            return max(-20000,min(20000,g))
        assert read(norm)==s,(b.fen(),read(norm),s)
        tally['queries']+=1; tally['changed']+=int(read(naive)!=s)
        tally['forced']+=int(force)
        st[zb.ST_PAWN_KEY]=orig
        return s
    for fen in fenlist:
        b=chess.Board(fen)
        assert b.is_valid()
        zb.set_fen(bd,st,fen);st[zb.ST_PLY]=0
        ze.nn_refresh(bd,acc,0,w,e.b1)
        orig=verify(b,0)
        init=st.copy()
        n=zb.gen_moves(bd,st,buf,False)
        count=0
        for m in buf[:n].tolist():
            ze.nn_push(bd,st,m,acc,0,w)
            if zb.make_move(bd,st,u,hs,m):
                mv=b.parse_uci(zb.move_to_uci(m))
                tally['ep']+=int(b.is_en_passant(mv))
                tally['promotions']+=int(bool(mv.promotion))
                tally['castling']+=int(b.is_castling(mv))
                tally['pawn_capture']+=int(b.piece_type_at(mv.to_square)==1)
                b.push(mv); verify(b,1); b.pop()
                zb.unmake_move(bd,st,u,m)
                count+=1
            assert np.array_equal(st,init)
        assert count==b.legal_moves.count()
        assert verify(b,0)==orig
    assert min(tally.values())>0
    return tally

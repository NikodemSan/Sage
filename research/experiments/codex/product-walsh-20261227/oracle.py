"""Independent integer reference for 1024 paired input features, with shared board constants and mop-up."""
import numpy as np
import chess

def check(zb,ze,e,fenlist,use_noise=True):
    bd,st,u,hs=zb.new_state()
    acc=np.zeros_like(e.acc)
    buf=np.empty(256,np.int32)
    w=e.w1.copy()
    if use_noise:
        w[:-1,512:]+=np.random.default_rng(191218).integers(-7,8,(6144,512),dtype=np.int16)
    assert w.shape==(6145,1024) and not np.array_equal(w[:,:512],w[:,512:])
    readout=e.raw.reshape(8,-1).astype(np.int64)
    assert readout.shape==(8,1025)
    tally=dict(queries=0,changed=0,ep=0,promotions=0,castling=0,pawn_capture=0)
    def verify(b,ply):
        colour=0 if b.turn else 1
        assert colour==st[zb.ST_SIDE]
        s=ze.evaluate(bd,st,1,ze.TBL_MG,ze.TBL_EG,acc,ply,w,e.w2,e.b2)
        assert s==ze.evaluate(bd,st,1,ze.TBL_MG,ze.TBL_EG,acc,ply,w,e.w2,e.b2)
        p=b.piece_map()
        ids=[64*(v.piece_type-1+6*int(not v.color))+i for i,v in p.items()]
        norm=acc[ply].view(np.int16)[:,:1024].astype(np.int64)
        naive=norm.copy(); naive[:,512:]=norm[:,:512]
        for perspective in (0,1):
            oriented=b.mirror() if perspective else b
            ksq=oriented.king(True)
            k=ksq//16*2+ksq%8//4
            features=[768*k+64*(v.piece_type-1+6*int(not v.color))+i for i,v in oriented.piece_map().items()]
            assert np.array_equal(norm[perspective],w[-1]+w[features].sum(0,dtype=np.int64))
        taper=min(24,sum(int(ze.PHASE[a//64]) for a in ids))
        linear=(int(ze.MG[ids].sum())*taper+int(ze.EG[ids].sum())*(24-taper))//24
        if colour:linear=-linear
        bucket=min(7,(len(ids)-2)//4)
        head=readout[bucket]
        mat=sum(int(zb.PIECE_VAL[a//64+1]) for a in ids if (a//64)%6!=5)
        def read(v):
            x=np.concatenate([v[colour],v[colour^1]])
            a,c,d,f=np.clip(x,0,255).reshape(4,512)
            total=int((a*c)@head[:512]+(d*f)@head[512:1024])+int(head[-1])*255**2
            x=np.concatenate((a*c,d*f))
            grouped=(e.projection[bucket].astype(np.int64)*(x//512)).reshape(8,32,4,8).sum((1,3))
            a,c,d,f=grouped.T
            u=np.r_[a+c+d+f,a-c+d-f,a+c-d-f,a-c-d+f]+e.offset[bucket]
            units=np.clip((u+64)//128,0,255)
            total+=int(e.final[bucket]@(units*units))
            g=(linear+total*400//(255**2*4096))*(208+mat//120)//256
            g-=g*b.halfmove_clock//212
            if len(ids)<=6 and ze.MOPUP_ENABLED:g+=ze.mop_up_term(bd,st,acc,ply,1024,len(ids))
            return max(-20000,min(20000,g))
        assert read(norm)==s,(b.fen(),read(norm),s)
        tally['queries']+=1; tally['changed']+=int(read(naive)!=s)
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

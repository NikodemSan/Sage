"""Independent integer reference for 1024 channels with four terms per pair, with shared board constants and mop-up."""
import numpy as np
import chess

def check(zb,ze,e,fenlist,use_noise=True):
    bd,st,u,hs=zb.new_state()
    acc=np.zeros_like(e.acc)
    buf=np.empty(256,np.int32)
    w=e.w1.copy()
    assert w.shape==(6145,1024) and not np.array_equal(w[:,:512],w[:,512:])
    output=e.w2.copy()
    a=output.reshape(8,2049)
    if use_noise:
        rng=np.random.default_rng(20122026)
        for start in (512,1536):a[:,start:start+512]+=rng.integers(-256,257,(8,512))
    readout=a.astype(np.int64)
    assert np.array_equal(a,readout)
    tally=dict(queries=0,changed=0,ep=0,promotions=0,castling=0,pawn_capture=0)
    def verify(b,ply):
        colour=0 if b.turn else 1
        assert colour==st[zb.ST_SIDE]
        s=ze.evaluate(bd,st,1,ze.TBL_MG,ze.TBL_EG,acc,ply,w,output,e.b2)
        assert s==ze.evaluate(bd,st,1,ze.TBL_MG,ze.TBL_EG,acc,ply,w,output,e.b2)
        p=b.piece_map()
        ids=[64*(v.piece_type-1+6*int(not v.color))+i for i,v in p.items()]
        norm=acc[ply,:,:1024].astype(np.int64)
        for perspective in (0,1):
            oriented=b.mirror() if perspective else b
            ksq=oriented.king(True)
            k=ksq//16*2+ksq%8//4
            features=[768*k+64*(v.piece_type-1+6*int(not v.color))+i for i,v in oriented.piece_map().items()]
            assert np.array_equal(norm[perspective],w[-1]+w[features].sum(0,dtype=np.int64))
        taper=min(24,sum(int(ze.PHASE[a//64]) for a in ids))
        linear=(int(ze.MG[ids].sum())*taper+int(ze.EG[ids].sum())*(24-taper))//24
        if colour:linear=-linear
        head=readout[min(7,(len(ids)-2)//4)]
        mat=sum(int(zb.PIECE_VAL[a//64+1]) for a in ids if (a//64)%6!=5)
        def read(cross):
            left=np.clip(norm[:,:512],0,255)
            right=np.clip(norm[:,512:],0,255)
            total=int(head[-1])*255**2
            for ix,turn in enumerate((colour,colour^1)):
                total+=int((left[turn]*right[turn])@head[ix*1024:ix*1024+512])
                if cross:total+=int((left[turn]*right[1-turn])@head[ix*1024+512:(ix+1)*1024])
            g=(linear+total*400//(255**2*4096))*(208+mat//120)//256
            g-=g*b.halfmove_clock//212
            if len(ids)<=6 and ze.MOPUP_ENABLED:g+=ze.mop_up_term(bd,st,acc,ply,1024,len(ids))
            return max(-20000,min(20000,g))
        assert read(True)==s,(b.fen(),read(True),s)
        tally['queries']+=1; tally['changed']+=int(read(False)!=s)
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

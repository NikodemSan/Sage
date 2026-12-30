"""Original residual NNUE adapter. Deferred feature deltas; direct integer head.

The board/search infrastructure is adapted from the user's supplied Fable.
No third-party engine source is included or translated.
"""
import numpy as np
import os
from zpaired import paired, pack
from numba import njit, int8, int16, int32, int64, float64
from zboard import (fixed,SQ120,SQ64,EMPTY,ST_SIDE,ST_HALF,ST_KSQ_W,ST_KSQ_B,WHITE,BLACK,
                    M_FROM,M_TO,M_PROMO,F_EP,F_CASTLE,PIECE_TYPE,PIECE_VAL)
from sl_spec import MG,EG,PHASE,QA,QB,CP_SCALE
CACHE_CHAINS = os.environ.get('SAGE_STAGE3_CACHE_CHAINS','1') == '1'
MOPUP_ENABLED = os.environ.get('SAGE_STAGE3E_MOPUP','1') == '1'
MOPUP_MAX_PIECES = 6
MOPUP_MIN_MATERIAL = 500
MOPUP_EDGE_WEIGHT = 16
MOPUP_KING_WEIGHT = 8
META_COUNT_UNIT = 1 << 16
META_MAJOR_UNIT = 1 << 20
MOPUP_GEOM=np.zeros((64,64),np.int16)
for _wk in range(64):
    _wf=_wk&7; _wr=_wk>>3
    for _lk in range(64):
        _lf=_lk&7; _lr=_lk>>3
        _edge=3-min(_lf,7-_lf,_lr,7-_lr)
        _dist=max(abs(_wf-_lf),abs(_wr-_lr))
        MOPUP_GEOM[_wk,_lk]=_edge*MOPUP_EDGE_WEIGHT+max(0,7-_dist)*MOPUP_KING_WEIGHT
TBL_MG=np.zeros((13,64),np.int32)
TBL_EG=np.zeros((13,64),np.int32)
for p in range(1,13):
    TBL_MG[p]=MG[(p-1)*64:p*64]
    TBL_EG[p]=EG[(p-1)*64:p*64]

def king_region_table(weights_path=os.path.join(os.path.dirname(os.path.abspath(__file__)),'weights.npz')):
    """King region per (side-relative) square. Read from the net's metadata contract
    ('king_region', an arithmetic formula in rank and file) so a net with a different king
    bucketing can be dropped in; defaults to the sl-v1 8-region layout."""
    expr='2*(rank//2)+(file//4)'
    try:
        import json
        meta=json.loads(str(np.load(weights_path)['metadata']))
        cand=str(meta.get('contract',{}).get('king_region',expr))
        if cand and set(cand)<=set('0123456789+-*/%() rankfile'):
            expr=cand
    except Exception:
        pass
    table=np.zeros(64,np.int64)
    for sq in range(64):
        table[sq]=int(eval(expr,{'__builtins__':{}},{'rank':sq//8,'file':sq%8}))
    return table
KING_REGION=king_region_table()

@fixed((int64, int64))
def region(sq,nb):
    return 0 if nb==1 else KING_REGION[sq]

# Low 12 bits are White, high 12 bits are Black, before adding king regions.
ROW_PAIR=np.empty((768,4),np.int32)
for _idx in range(768):
    _piece,_sq=divmod(_idx,64)
    for _flags in range(4):
        _white=_piece*192+_sq+(0,48,112,144)[_flags]
        _black=((_piece+6)%12)*192+(_sq^56)+(0,112,48,144)[_flags]
        ROW_PAIR[_idx,_flags]=_white+(_black<<12)

@njit(cache=False,inline='always')
def pawn_state(bd,t,ignore):
    # Bits are absolute colours. On the new destination the mover has left its source.
    white=((bd[t-9]==1) & (t-9!=ignore)) | ((bd[t-11]==1) & (t-11!=ignore))
    black=((bd[t+9]==7) & (t+9!=ignore)) | ((bd[t+11]==7) & (t+11!=ignore))
    return int(white)+2*int(black)

@njit(cache=False,inline='always')
def feature(p,sq,side,bucket,flags):
    if side==1:
        p=p+6 if p<=6 else p-6
        sq^=56
        flags=((flags&1)<<1)|(flags>>1)
    # A White pawn cannot cover ranks 1-2. Black cannot cover 7-8.
    # Ranges are 0..63, 64..111, 112..159 and 160..191.
    shift=0 if flags==0 else (48 if flags==1 else (112 if flags==2 else 144))
    return (bucket*12+p-1)*192+sq+shift

@fixed((int8[::1],int32[:, :, ::1],int64,int64,int64,int64,int64,int64,int64,int64))
def switch_pawn(bd,acc,child,h,q,pawn,fr,to,capsq,post):
    # Removing or adding one pawn flips one bit unless the other pawn covers it.
    # For a legal pawn move the influence ranks of all switched pawns are distinct.
    direction=10 if pawn==1 else -10
    toggle=1 if pawn==1 else 2
    for step in (-1,1):
        t=q+direction+step
        pc=bd[t]
        if pc<=0 or t==fr or t==to or t==capsq or bd[q+2*step]==pawn:
            continue
        sq=SQ64[t]
        before=pawn_state(bd,t,-1)^(toggle if post else 0)
        after=before^toggle
        idx=(pc-1)*64+sq
        old_rows=ROW_PAIR[idx,before]
        new_rows=ROW_PAIR[idx,after]
        count=acc[child,0,h+3]
        n=count>>3
        for side in range(2):
            base=acc[child,side,h+1]*2304
            old=base+((old_rows>>(12*side))&4095)
            new=base+((new_rows>>(12*side))&4095)
            acc[child,side,h+16+n]=(old<<15)|new
            acc[child,side,h+3]=count+8

@fixed((int8[::1], int32[:, :, ::1], int64, int64, int16[:, ::1]))
def rebuild_side(bd,acc,ply,side,w1):
    h=w1.shape[1]; bucket=acc[ply,side,h+1]
    # contiguous 1-D row views keep the inner loops vectorisable
    dst=acc[ply,side].view(np.int16); bias=w1[w1.shape[0]-1]
    for k in range(h): dst[k]=bias[k]
    for sq in range(64):
        p=bd[SQ120[sq]]
        if p!=EMPTY:
            row=w1[feature(p,sq,side,bucket,pawn_state(bd,SQ120[sq],-1))]
            for k in range(h): dst[k]+=row[k]
    acc[ply,side,h]=1

@fixed((int8[::1], int32[:, :, ::1], int64, int16[:, ::1], int16[::1]))
def nn_refresh(bd,acc,ply,w1,b1):
    h=w1.shape[1]; nb=(w1.shape[0]-1)//2304
    mg=0; eg=0; phase=0; count=0; wmeta=0; bmeta=0
    for sq in range(64):
        p=bd[SQ120[sq]]
        if p:
            mg+=MG[(p-1)*64+sq]; eg+=EG[(p-1)*64+sq]; phase+=PHASE[p-1]; count+=1
            typ=PIECE_TYPE[p]
            if typ!=6:
                unit=PIECE_VAL[p]+META_COUNT_UNIT+(META_MAJOR_UNIT if typ==4 or typ==5 else 0)
                if p<=6: wmeta+=unit
                else: bmeta+=unit
            if p==6: acc[ply,0,h+1]=region(sq,nb)
            elif p==12: acc[ply,1,h+1]=region(sq^56,nb)
    acc[ply,0,h+12]=mg; acc[ply,0,h+13]=eg; acc[ply,0,h+14]=phase; acc[ply,0,h+15]=count
    # Side-1 metadata tail is unused by the NNUE path; keep compact material
    # summaries here so bare-king mop-up detection is O(1) in evaluate().
    acc[ply,1,h+12]=wmeta; acc[ply,1,h+13]=bmeta
    for side in range(2):
        acc[ply,side,h+2]=0; acc[ply,side,h+3]=0
        rebuild_side(bd,acc,ply,side,w1)

UNIT=np.zeros(13,np.int32)
for _p in range(1,13):
    _t=PIECE_TYPE[_p]
    if _t!=6:
        UNIT[_p]=PIECE_VAL[_p]+META_COUNT_UNIT+(META_MAJOR_UNIT if _t==4 or _t==5 else 0)

@njit(cache=False,inline='always')
def set_rows(acc,child,k,a,b,idx,flags):
    pair=ROW_PAIR[idx,flags]
    acc[child,0,k]=a+(pair&4095)
    acc[child,1,k]=b+(pair>>12)

@fixed((int8[::1], int64, int64, int32, int32[:, :, ::1], int64, int16[:, ::1], int64))
def nn_commit(bd,p,cap,m,acc,ply,w1,post):
    # Search passes the legal child. The standalone API passes the parent.
    # Drop the landing square from the source mask and restore a captured
    # pawn's attack explicitly. This works identically on either board.
    h=w1.shape[1]; child=ply+1
    fr=m&M_FROM; to=(m&M_TO)>>7; promo=(m&M_PROMO)>>14
    landing=promo+(6 if p>6 else 0) if promo else p
    src=(p-1)*64+SQ64[fr]
    dst=(landing-1)*64+SQ64[to]
    target=to
    if m&F_EP: target=to-10 if p==1 else to+10
    start=pawn_state(bd,fr,to)
    delta=fr-target
    if cap==1 and (delta==9 or delta==11): start|=1
    elif cap==7 and (delta==-9 or delta==-11): start|=2
    finish=pawn_state(bd,to,fr)
    a=acc[ply,0,h+1]; b=acc[ply,1,h+1]
    if p==6: a=region(SQ64[to],(w1.shape[0]-1)//2304)
    elif p==12: b=region(SQ64[to]^56,(w1.shape[0]-1)//2304)
    acc[child,0,h]=0; acc[child,1,h]=0
    acc[child,0,h+1]=a; acc[child,1,h+1]=b
    acc[child,0,h+2]=int(a!=acc[ply,0,h+1])
    acc[child,1,h+2]=int(b!=acc[ply,1,h+1])
    a*=2304; b*=2304
    set_rows(acc,child,h+4,a,b,src,start)
    mg=acc[ply,0,h+12]+MG[dst]-MG[src]
    eg=acc[ply,0,h+13]+EG[dst]-EG[src]
    phase=acc[ply,0,h+14]
    count=acc[ply,0,h+15]
    white=acc[ply,1,h+12]; black=acc[ply,1,h+13]
    if promo:
        phase+=PHASE[landing-1]-PHASE[p-1]
        if p<=6: white+=UNIT[landing]-UNIT[p]
        else: black+=UNIT[landing]-UNIT[p]
    if cap:
        victim=(cap-1)*64+SQ64[target]
        mg-=MG[victim]; eg-=EG[victim]
        phase-=PHASE[cap-1]; count-=1
        if cap<=6: white-=UNIT[cap]
        else: black-=UNIT[cap]
        # A normal pawn capture covered its victim. In en passant neither
        # endpoint attacks the bypassed pawn square.
        flags=finish
        if m&F_EP: flags=pawn_state(bd,target,-1)
        elif p==1: flags|=1
        elif p==7: flags|=2
        set_rows(acc,child,h+5,a,b,victim,flags)
        set_rows(acc,child,h+6,a,b,dst,finish)
        length=3
    else:
        set_rows(acc,child,h+5,a,b,dst,finish)
        length=2
        if m&F_CASTLE:
            rf=fr+3 if to>fr else fr-4
            rt=fr+1 if to>fr else fr-1
            r0=(p-3)*64+SQ64[rf]; r1=(p-3)*64+SQ64[rt]
            mg+=MG[r1]-MG[r0]; eg+=EG[r1]-EG[r0]
            set_rows(acc,child,h+6,a,b,r0,pawn_state(bd,rf,-1))
            set_rows(acc,child,h+7,a,b,r1,pawn_state(bd,rt,-1))
            length=4
    acc[child,0,h+3]=length; acc[child,1,h+3]=length
    acc[child,0,h+12]=mg; acc[child,0,h+13]=eg
    acc[child,0,h+14]=phase; acc[child,0,h+15]=count
    acc[child,1,h+12]=white; acc[child,1,h+13]=black
    if p==1 or p==7:
        switch_pawn(bd,acc,child,h,fr,p,fr,to,target,post)
        if not promo: switch_pawn(bd,acc,child,h,to,p,fr,to,target,post)
    if cap==1 or cap==7:
        switch_pawn(bd,acc,child,h,target,cap,fr,to,target,post)

@fixed((int8[::1], int32[::1], int32, int32[:, :, ::1], int64, int16[:, ::1]))
def nn_push(bd,st,m,acc,ply,w1):
    p=bd[m&M_FROM]; target=(m&M_TO)>>7
    if m&F_EP: target=target-10 if p==1 else target+10
    nn_commit(bd,p,bd[target],m,acc,ply,w1,0)

@fixed((int32[:, :, ::1], int64, int64, int64, int16[:, ::1]))
def apply_deltas(acc,node,side,h,w1):
    """acc[node] = acc[node-1] + feature deltas recorded for node (one fused pass)."""
    dst=acc[node,side].view(np.int16); src=acc[node-1,side].view(np.int16)
    nd=acc[node,side,h+3]&7
    if not nd:
        for k in range(h): dst[k]=src[k]
        return
    f=w1[acc[node,side,h+4]]
    g=w1[acc[node,side,h+5]]
    if nd==2:
        # Ordinary move or non-capture promotion.
        for k in range(h): dst[k]=src[k]-f[k]+g[k]
    elif nd==3:
        # The captured piece precedes the landing piece, also for en passant.
        a=w1[acc[node,side,h+6]]
        for k in range(h): dst[k]=src[k]-f[k]-g[k]+a[k]
    else:
        # Castling stores successive king and rook moves.
        r=w1[acc[node,side,h+6]]
        a=w1[acc[node,side,h+7]]
        for k in range(h): dst[k]=src[k]-f[k]+g[k]-r[k]+a[k]

@fixed((int8[::1], int32[:, :, ::1], int64, int64, int16[:, ::1]))
def ensure(bd,acc,ply,side,w1):
    h=w1.shape[1]
    if acc[ply,side,h]: return
    ancestor=ply; refresh=False
    while ancestor>0 and not acc[ancestor,side,h]:
        if acc[ancestor,side,h+2]: refresh=True
        ancestor-=1
    if refresh or not acc[ancestor,side,h]:
        rebuild_side(bd,acc,ply,side,w1); return
    # All regions in this chain match, so each ancestor can be reconstructed
    # from feature deltas without restoring its board. Cache it for siblings.
    for node in range(ancestor+1,ply+1):
        apply_deltas(acc,node,side,h,w1)
        count=acc[node,side,h+3]>>3
        if count:
            dst=acc[node,side].view(np.int16)
            for d in range(count):
                pair=acc[node,side,h+16+d]
                old=w1[pair>>15]
                new=w1[pair&32767]
                for k in range(h):
                    dst[k]=dst[k]-old[k]+new[k]
        acc[node,side,h]=1

@njit(cache=False, inline='always')
def mop_up_term(bd,st,acc,ply,h,count):
    """Small geometric bonus in trivially won bare-king endings.

    Material summaries are maintained incrementally in unused accumulator
    metadata slots, so this hot-path check does not scan the board. The
    board is only read for bishop+knight, to find the bishop's colour.
    """
    if not MOPUP_ENABLED or count > MOPUP_MAX_PIECES:
        return 0
    wmeta=int(acc[ply,1,h+12]); bmeta=int(acc[ply,1,h+13])
    wmat=wmeta & 0xFFFF; bmat=bmeta & 0xFFFF
    wnon=(wmeta >> 16) & 0xF; bnon=(bmeta >> 16) & 0xF
    wmajor=(wmeta >> 20) & 0xF; bmajor=(bmeta >> 20) & 0xF
    winner=-1
    kbn=False
    if bnon==0 and ((wmat>=MOPUP_MIN_MATERIAL and wmajor>0) or (wnon==2 and wmat==660)):
        winner=WHITE
    elif wnon==0 and ((bmat>=MOPUP_MIN_MATERIAL and bmajor>0) or (bnon==2 and bmat==660)):
        winner=BLACK
    elif bnon==0 and wnon==2 and wmat==650:
        winner=WHITE; kbn=True
    elif wnon==0 and bnon==2 and bmat==650:
        winner=BLACK; kbn=True
    else:
        return 0
    if winner==WHITE:
        wksq=SQ64[st[ST_KSQ_W]]; lksq=SQ64[st[ST_KSQ_B]]
    else:
        wksq=SQ64[st[ST_KSQ_B]]; lksq=SQ64[st[ST_KSQ_W]]
    bonus=int(MOPUP_GEOM[wksq,lksq])
    if kbn:
        # Bishop and knight: mate only happens in a corner of the bishop's colour,
        # so reward distance to the nearer such corner (a1/h8 dark, a8/h1 light).
        bpiece=3 if winner==WHITE else 9
        bc=0
        for i in range(64):
            if bd[SQ120[i]]==bpiece:
                bc=((i>>3)+(i&7))&1
                break
        lf=lksq&7; lr=lksq>>3
        if bc==0:
            d=min(max(lf,lr),max(7-lf,7-lr))
        else:
            d=min(max(lf,7-lr),max(7-lf,lr))
        bonus+=24*(7-d)
    return bonus if st[ST_SIDE]==winner else -bonus

@fixed((int8[::1], int32[::1], int32[:, :, ::1], int64, int16[:, ::1], int16[::1]))
def evaluate_net(bd, st, acc, ply, w1, w2):
    h=w1.shape[1]
    ensure(bd,acc,ply,0,w1); ensure(bd,acc,ply,1,w1)
    count=acc[ply,0,h+15]; phase=min(24,acc[ply,0,h+14])
    base=(acc[ply,0,h+12]*phase+acc[ply,0,h+13]*(24-phase))//24
    side=st[ST_SIDE]
    if side: base=-base
    # Neural channels occupy the first h int16 cells of each int32 row.
    # The original metadata at int32 indices h through h+15 is untouched.
    total=np.int64(0)
    if h==1024:
        bucket=min(7,max(0,(count-2)//4))
        offset=bucket*(h+4)
        total=paired(acc[ply,side].view(np.int16),acc[ply,side^1].view(np.int16),
                     w2[offset:offset+h+4],h)
    result=base+(total*CP_SCALE)//(QA*QA*QB)
    # Scale with material left on the board (trade when ahead, keep pieces when behind) and
    # fade toward zero as the fifty-move counter grows so a winning side keeps making progress.
    wmat=int(acc[ply,1,h+12])&0xFFFF; bmat=int(acc[ply,1,h+13])&0xFFFF
    result=result*(208+(wmat+bmat)//120)//256
    result-=result*int(st[ST_HALF])//212
    if MOPUP_ENABLED and count<=MOPUP_MAX_PIECES:
        result+=mop_up_term(bd,st,acc,ply,h,count)
    return min(20000,max(-20000,result))

def dummy_nn():
    return np.zeros((769,256),np.int16),np.zeros(256,np.int16),np.zeros(8*513,np.int16),np.int32(0)


@fixed((int8[::1], int32[::1], int64, int32[:, ::1], int32[:, ::1], int32[:, :, ::1], int64, int16[:, ::1], int16[::1], int32))
def evaluate(bd,st,mode,tbl_mg,tbl_eg,acc,ply,w1,w2,b2):
    return evaluate_net(bd, st, acc, ply, w1, w2)

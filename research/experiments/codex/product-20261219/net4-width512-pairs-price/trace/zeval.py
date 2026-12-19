"""Original residual NNUE adapter. Deferred feature deltas; direct integer head.

The board/search infrastructure is adapted from the user's supplied Fable.
No third-party engine source is included or translated.
"""
import numpy as np
import os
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

@fixed((int64, int64, int64, int64))
def feature(p,sq,side,bucket):
    if side==1:
        p=((p-1+6)%12)+1; sq^=56
    return bucket*768+(p-1)*64+sq

@fixed((int8[::1], int32[:, :, ::1], int64, int64, int16[:, ::1]))
def rebuild_side(bd,acc,ply,side,w1):
    h=w1.shape[1]; bucket=acc[ply,side,h+1]
    # contiguous 1-D row views keep the inner loops vectorisable
    dst=acc[ply,side]; bias=w1[w1.shape[0]-1]
    for k in range(h): dst[k]=bias[k]
    for sq in range(64):
        p=bd[SQ120[sq]]
        if p!=EMPTY:
            row=w1[feature(p,sq,side,bucket)]
            for k in range(h): dst[k]+=row[k]
    acc[ply,side,h]=1

@fixed((int8[::1], int32[:, :, ::1], int64, int16[:, ::1], int16[::1]))
def nn_refresh(bd,acc,ply,w1,b1):
    h=w1.shape[1]; nb=(w1.shape[0]-1)//768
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

@fixed((int32[:, :, ::1], int64, int64, int64, int64, int64))
def record_delta(acc,child,h,p,sq,sign):
    for side in range(2):
        n=acc[child,side,h+3]
        acc[child,side,h+4+n]=feature(p,sq,side,acc[child,side,h+1])
        acc[child,side,h+8+n]=sign
        acc[child,side,h+3]=n+1
    idx=(p-1)*64+sq
    acc[child,0,h+12]+=sign*MG[idx]; acc[child,0,h+13]+=sign*EG[idx]
    acc[child,0,h+14]+=sign*PHASE[p-1]; acc[child,0,h+15]+=sign
    typ=PIECE_TYPE[p]
    if typ!=6:
        unit=PIECE_VAL[p]+META_COUNT_UNIT+(META_MAJOR_UNIT if typ==4 or typ==5 else 0)
        acc[child,1,h+12 if p<=6 else h+13]+=sign*unit

@fixed((int8[::1], int32[::1], int32, int32[:, :, ::1], int64, int16[:, ::1]))
def nn_push(bd,st,m,acc,ply,w1):
    # Called before make: only record O(1) metadata, no H-wide neural update.
    h=w1.shape[1]; child=ply+1; nb=(w1.shape[0]-1)//768
    fr=m&M_FROM; to=(m&M_TO)>>7; p=bd[fr]; promo=(m&M_PROMO)>>14
    for side in range(2):
        acc[child,side,h]=0; acc[child,side,h+2]=0; acc[child,side,h+3]=0
        bucket=acc[ply,side,h+1]
        if (p==6 and side==0) or (p==12 and side==1):
            sq=SQ64[to] if side==0 else SQ64[to]^56
            newbucket=region(sq,nb); acc[child,side,h+2]=int(newbucket!=bucket); bucket=newbucket
        acc[child,side,h+1]=bucket
    for k in range(12,16): acc[child,0,h+k]=acc[ply,0,h+k]
    acc[child,1,h+12]=acc[ply,1,h+12]; acc[child,1,h+13]=acc[ply,1,h+13]
    record_delta(acc,child,h,p,SQ64[fr],-1)
    captured=bd[to]
    if m&F_EP:
        capsq=to-10 if p==1 else to+10
        record_delta(acc,child,h,bd[capsq],SQ64[capsq],-1)
    elif captured:
        record_delta(acc,child,h,captured,SQ64[to],-1)
    promoted=promo+(6 if p>6 else 0) if promo else p
    record_delta(acc,child,h,promoted,SQ64[to],1)
    if m&F_CASTLE:
        rf=fr+3 if to>fr else fr-4; rt=fr+1 if to>fr else fr-1
        record_delta(acc,child,h,bd[rf],SQ64[rf],-1)
        record_delta(acc,child,h,bd[rf],SQ64[rt],1)

@fixed((int32[:, :, ::1], int64, int64, int64, int16[:, ::1]))
def apply_deltas(acc,node,side,h,w1):
    """acc[node] = acc[node-1] + feature deltas recorded for node (one fused pass)."""
    dst=acc[node,side]; src=acc[node-1,side]
    nd=acc[node,side,h+3]
    a0=-1; a1=-1; r0=-1; r1=-1; r2=-1
    for d in range(nd):
        idx=acc[node,side,h+4+d]
        if acc[node,side,h+8+d]>0:
            if a0<0: a0=idx
            else: a1=idx
        else:
            if r0<0: r0=idx
            elif r1<0: r1=idx
            else: r2=idx
    if a0<0 or r0<0 or r2>=0:
        # generic path (never taken for ordinary chess moves)
        for k in range(h): dst[k]=src[k]
        for d in range(nd):
            row=w1[acc[node,side,h+4+d]]; sign=acc[node,side,h+8+d]
            for k in range(h): dst[k]+=sign*row[k]
        return
    ra=w1[a0]; rs=w1[r0]
    if a1<0 and r1<0:
        for k in range(h): dst[k]=src[k]+ra[k]-rs[k]
    elif a1<0:
        rs1=w1[r1]
        for k in range(h): dst[k]=src[k]+ra[k]-rs[k]-rs1[k]
    else:
        ra1=w1[a1]
        if r1<0:
            for k in range(h): dst[k]=src[k]+ra[k]+ra1[k]-rs[k]
        else:
            rs1=w1[r1]
            for k in range(h): dst[k]=src[k]+ra[k]+ra1[k]-rs[k]-rs1[k]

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

@fixed((int32[::1], int32[::1], float64[::1], float64[::1], int64), fastmath=True)
def output_dot(us,them,wu,wt,h):
    """Sum of SCReLU(us)*wu + SCReLU(them)*wt. Computed in float64 so it vectorises; every
    term is an integer below 2**31 and the total stays far below 2**53, so it is exact.
    Compiled as its own function: numba's IR-level inline='always' drops the fastmath flags
    into the non-fastmath caller, leaving a scalar add chain (5x slower on Zen 4)."""
    t=0.0
    for k in range(h):
        a=min(QA,max(0,us[k])); b=min(QA,max(0,them[k]))
        t+=float(a*a)*wu[k]+float(b*b)*wt[k]
    return np.int64(t)


# Pawn features are independent of the king regions and of side to move.
# Row packing uses the accumulator tail, disjoint from all search plies.
from zboard import ST_PAWN_KEY,ST_OCCUPANCY,ST_PAWNS,MAX_PLY
PCOUNT=1488
PWIDTH=256
PBASE=6144
CACHE_SIZE=4096
CACHE_BEGIN=MAX_PLY+2
def _pair_ids():
    rows=np.full((96,96),-1,np.int32)
    n=PBASE
    for a in range(96):
        for b in range(a+1,96):
            if a%48!=b%48 and abs(a%8-b%8)<=1:
                rows[a,b]=rows[b,a]=n
                n+=1
    assert n==PBASE+PCOUNT
    f=[((i%48+8)^56)-8+(1-i//48)*48 for i in range(96)]
    return rows,rows[np.ix_(f,f)].copy()
PIDS,OPIDS=_pair_ids()

@fixed((int8[::1],int32[::1],int32[::1],int64,int16[:, ::1]))
def pair_refresh(bd,aw,ab,o,w1):
    # The last 16 spare words in the second side are temporary pawn ids.
    for t in range(PWIDTH):
        aw[o+t]=0
        ab[o+t]=0
    first=0
    n=0
    for f in range(8):
        start=n
        for sq in range(8+f,56,8):
            p=bd[SQ120[sq]]
            if p!=1 and p!=7:continue
            a=sq-8+(48 if p==7 else 0)
            aw[524]+=n-first
            for j in range(first,n):
                b=ab[512+j]
                rw=w1[PIDS[a,b]]
                rb=w1[OPIDS[a,b]]
                for t in range(PWIDTH):
                    aw[o+t]+=rw[t]
                    ab[o+t]+=rb[t]
            if n<16:
                ab[512+n]=a
                n+=1
        first=start

@fixed((int8[::1],int32[::1],int32[:, :, ::1],int16[:, ::1]))
def pair_slot(bd,st,acc,w1):
    i=st[ST_PAWN_KEY]&(CACHE_SIZE-1)
    r=CACHE_BEGIN+(i>>1)
    q=512+(i&1)*5
    tag=acc[r,0]
    tag[522]+=1
    lo=st[ST_PAWNS]; hi=st[ST_PAWNS+1]
    wlo=lo&st[ST_OCCUPANCY]; whi=hi&st[ST_OCCUPANCY+1]
    if (tag[q]==0 or tag[q+1]!=lo or tag[q+2]!=hi or tag[q+3]!=wlo or tag[q+4]!=whi):
        tag[523]+=1
        pair_refresh(bd,tag,acc[r,1],(i&1)*PWIDTH,w1)
        tag[q]=1; tag[q+1]=lo; tag[q+2]=hi; tag[q+3]=wlo; tag[q+4]=whi
    return i

@fixed((int32[::1],int32[::1],int32[::1],int32[::1],int64,float64[::1],float64[::1]),fastmath=True)
def pair_dot(us,them,ou,ot,o,wu,wt):
    total=0.0
    for k in range(PWIDTH):
        a=min(QA,max(0,us[k]+ou[k+o])); b=min(QA,max(0,them[k]+ot[k+o]))
        total+=float(a*a)*wu[k]+float(b*b)*wt[k]
    for k in range(PWIDTH,512):
        a=min(QA,max(0,us[k])); b=min(QA,max(0,them[k]))
        total+=float(a*a)*wu[k]+float(b*b)*wt[k]
    return np.int64(total)


@fixed((int8[::1], int32[::1], int64, int32[:, ::1], int32[:, ::1], int32[:, :, ::1], int64, int16[:, ::1], float64[::1], int32))
def evaluate(bd,st,mode,tbl_mg,tbl_eg,acc,ply,w1,w2,b2):
    h=w1.shape[1]
    ensure(bd,acc,ply,0,w1); ensure(bd,acc,ply,1,w1)
    count=acc[ply,0,h+15]; phase=min(24,acc[ply,0,h+14])
    base=(acc[ply,0,h+12]*phase+acc[ply,0,h+13]*(24-phase))//24
    side=st[ST_SIDE]
    if side: base=-base
    bucket=min(7,max(0,(count-2)//4)); offset=bucket*(2*h+1)
    if w1.shape[0]==PBASE+PCOUNT+1 and h==512:
        slot=pair_slot(bd,st,acc,w1)
        row=CACHE_BEGIN+(slot>>1)
        total=np.int64(w2[offset+2*h])*QA*QA+pair_dot(acc[ply,side],acc[ply,side^1],
              acc[row,side],acc[row,side^1],(slot&1)*PWIDTH,w2[offset:offset+h],w2[offset+h:offset+2*h])
    else:
        total=np.int64(w2[offset+2*h])*QA*QA+output_dot(acc[ply,side],acc[ply,side^1],w2[offset:offset+h],w2[offset+h:offset+2*h],h)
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
    return np.zeros((769,256),np.int16),np.zeros(256,np.int16),np.zeros(8*513,np.float64),np.int32(0)

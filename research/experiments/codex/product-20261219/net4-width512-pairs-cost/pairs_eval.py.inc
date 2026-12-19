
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
    lo=st[ST_PAWNS]; hi=st[ST_PAWNS+1]
    wlo=lo&st[ST_OCCUPANCY]; whi=hi&st[ST_OCCUPANCY+1]
    if (tag[q]==0 or tag[q+1]!=lo or tag[q+2]!=hi or tag[q+3]!=wlo or tag[q+4]!=whi):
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


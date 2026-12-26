"""Paired differences, two saturated pressure states, and a sparse ridge solver."""
import os
for k in ('MKL_NUM_THREADS','NUMBA_NUM_THREADS','OPENBLAS_NUM_THREADS','OMP_NUM_THREADS'):
    os.environ[k]='1'
import numpy as np
from numba import njit

PLACEMENT=1+768+6144*2
FULL=PLACEMENT+3*12+3*768
RIDGE=128.
KINDS=('placement','short','full')


def directions():
    table=np.full((768,8,7),-1,dtype=np.int16)
    for code in range(768):
        square=code%64
        r,c=divmod(square,8)
        kind=code//64%6
        rays=[]
        for dy in range(-2,3):
            for dx in range(-2,3):
                d=max(abs(dx),abs(dy))
                if not d:
                    continue
                if kind==0:
                    yes=dy==(1 if code<384 else -1) and abs(dx)==1
                elif kind==1:
                    yes=abs(dx*dy)==2
                elif d!=1:
                    yes=False
                elif kind==2:
                    yes=dx*dy!=0
                elif kind==3:
                    yes=dx*dy==0
                else:
                    yes=True
                if yes:
                    rays.append((dy,dx))
        for axis,(dy,dx) in enumerate(rays):
            for step in range(1,8 if 2<=kind<=4 else 2):
                y=r+dy*step
                x=c+dx*step
                if not (0<=x<=7 and 0<=y<=7):
                    break
                table[code,axis,step-1]=y*8+x
    return table


RAYS=directions()


@njit
def views(rows,rays,mode):
    # Rows hold absolute white-oriented boards. Express both armies relative
    # to the player to move before indexing squares and pawn attacks.
    m=len(rows)
    out=np.empty((m,160),np.int16)
    widths=np.empty(m,np.int16)
    status=np.zeros((2,4),np.int64)
    board=np.empty(64,np.int16)
    influence=np.empty((2,64),np.uint8)
    codes=np.empty(32,np.int32)
    for j in range(m):
        board[:]=-1
        influence[:,:]=0
        n=0
        own=-1
        other=-1
        for i in range(32):
            w=int(rows[j,i])
            if w==768:
                break
            assert 0<=w<768
            if rows[j,35]:
                w=((w+384)%768)^56
            sq=w%64
            assert board[sq]==-1
            board[sq]=w
            codes[n]=w
            n+=1
            if w//64==5:
                own=sq
            if w//64==11:
                other=sq^56
        assert own>=0 and other>=0 and n>=7
        if mode:
            for i in range(n):
                w=codes[i]
                if mode==1 and w//64%6>=2:
                    continue
                for axis in range(8):
                    for dist in range(7):
                        dest=rays[w,axis,dist]
                        if dest<0:
                            break
                        if board[dest]>=0:
                            influence[w//384,dest]=1
                            break
        u=769+(2*(own//16)+(own%8)//4)*768
        v=769+6144+(2*(other//16)+(other%8)//4)*768
        k=0
        for i in range(n):
            w=codes[i]
            out[j,k]=1+w
            out[j,k+1]=u+w
            out[j,k+2]=v+(((w+384)%768)^56)
            k+=3
            if mode and w//64%6!=5:
                team=w//384
                tag=influence[team,w%64]+2*influence[team^1,w%64]
                status[team,tag]+=1
                if tag:
                    out[j,k]=PLACEMENT+3*(w//64)+tag-1
                    out[j,k+1]=PLACEMENT+36+3*w+tag-1
                    k+=2
        assert k<=160
        widths[j]=k
    return out,widths,status


@njit
def difference(rows,prior,mode,rays):
    idx,lens,status=views(rows,rays,mode)
    seen=np.full(FULL,-1,np.int32)
    count=np.zeros(FULL,np.int16)
    active=np.empty(320,np.int16)
    n=len(prior)
    cols=np.empty(321*n,np.int16)
    val=np.empty(321*n,np.float64)
    ptr=np.zeros(n+1,np.int32)
    start=0
    affected=0
    for i in range(n):
        assert rows[2*i,35]==rows[2*i+1,35]
        m=0
        for side in range(2):
            s=side*2-1
            j=i*2+side
            for k in range(lens[j]):
                col=idx[j,k]
                assert 0<col<FULL
                if seen[col]!=i:
                    seen[col]=i
                    count[col]=s
                    active[m]=col
                    m+=1
                else:
                    count[col]+=s
        cols[start]=0
        val[start]=prior[i]/128.
        start+=1
        added=False
        for k in range(m):
            col=active[k]
            if count[col]!=0:
                cols[start]=col
                val[start]=float(count[col])
                start+=1
                if col>=PLACEMENT:
                    added=True
        if added:
            affected+=1
        ptr[i+1]=start
    return cols[:start].copy(),val[:start].copy(),ptr,affected,status


def design(rows,prior,kind):
    assert len(rows)==2*len(prior) and rows.shape[1]==36
    mode=KINDS.index(kind)
    x=[]
    y=[]
    p=np.zeros(len(prior)+1,np.int32)
    counts=np.zeros((2,4),np.int64)
    affected=0
    for j in range(0,len(prior),4096):
        a,b,c,t,s=difference(rows[2*j:2*(j+4096)],prior[j:j+4096],mode,RAYS)
        p[j+1:j+len(c)]=c[1:]+p[j]
        x.append(a)
        y.append(b)
        counts+=s
        affected+=t
    nn=PLACEMENT if mode==0 else FULL
    ix=np.concatenate(x)
    del x
    vals=np.concatenate(y)
    del y
    assert ix.min()==0 and ix.max()<nn and p[-1]==len(ix)==len(vals)
    assert np.array_equal(ix[p[:-1]],np.zeros(len(prior),np.int16))
    return (ix,vals,p,nn),dict(pairs=len(prior),marked_differences=affected,status=counts.tolist(),nnz=int(p[-1]))


@njit
def predict(indices,values,ptr,n,w):
    result=np.empty(len(ptr)-1,np.float64)
    for i in range(len(result)):
        acc=0.
        for k in range(ptr[i],ptr[i+1]):
            acc+=values[k]*w[indices[k]]
        result[i]=acc
    return result


@njit
def precondition(indices,values,ptr,n,t):
    rhs=np.zeros(n,np.float64)
    diag=np.full(n,RIDGE,np.float64)
    for i in range(len(t)):
        for k in range(ptr[i],ptr[i+1]):
            v=values[k]
            j=indices[k]
            rhs[j]+=v*t[i]
            diag[j]+=v*v
    return rhs,1./diag


@njit
def normal(indices,values,ptr,n,x):
    out=RIDGE*x
    for i in range(len(ptr)-1):
        a=0.
        for k in range(ptr[i],ptr[i+1]):
            a+=values[k]*x[indices[k]]
        for k in range(ptr[i],ptr[i+1]):
            out[indices[k]]+=a*values[k]
    return out


def solve(block,target):
    b,inv=precondition(*block,target)
    norm=np.linalg.norm(b)
    assert norm>0
    w=np.zeros_like(b)
    r=b.copy()
    d=r*inv
    old=r @ d
    for step in range(1,1281):
        q=normal(*block,d)
        alpha=old/(d @ q)
        w+=alpha*d
        r-=alpha*q
        if np.linalg.norm(r)<1.e-6*norm:
            break
        z=inv*r
        new=r @ z
        d=z+(new/old)*d
        old=new
    error=float(np.linalg.norm(normal(*block,w)-b)/norm)
    assert error<2e-6 and np.isfinite(w).all()
    return w,dict(iterations=step,residual=error,columns=len(w),rmse=float(np.mean((predict(*block,w)-target)**2)**.5))

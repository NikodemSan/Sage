from pathlib import Path
import os,sys,json,hashlib
os.environ.update(NUMBA_NUM_THREADS='6',OPENBLAS_NUM_THREADS='6',OMP_NUM_THREADS='6')
R=Path(__file__).resolve().parent
D=R.parent
W=D/'net4-width512'
S=D/'net4-scale812'
sys.path.insert(0,str(W))
import numpy as np,numba as nb,chess
from sl_spec import MG,EG,PHASE,QA,QB,CP_SCALE
def read(p):return json.loads(p.read_bytes())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
net=W/'fast/run-4/epoch-4.npz'
assert sha(net)=='04384baf00ee8e6cd9b7362168939c95d9a13893fdc8fe68425a2a5cbdd01982'
z=dict(np.load(net,allow_pickle=False))
assert np.array_equal(z['mg'],MG) and np.array_equal(z['eg'],EG)
MAT=np.array([100,320,330,500,900,0]*2)
# Attack lookup from empty-board pseudo-attacks and blockers.
TO=np.full((12,64,28),-1,np.int16)
BET=np.zeros((64,64),np.uint64)
for f in range(64):
    for q in range(64):BET[f,q]=chess.between(f,q)
    for p in range(12):
        b=chess.Board.empty()
        b.set_piece_at(f,chess.Piece(1+p%6,p<6))
        a=list(b.attacks(f))
        TO[p,f,:len(a)]=a
@nb.njit(fastmath=True)
def static(pcs,side,w,h):
    a=np.empty(512,np.int32)
    b=np.empty(512,np.int32)
    mg=0;eg=0;mat=0;phase=0;cnt=0;wk=0;bk=0
    for x in pcs:
        if x==768:break
        cnt+=1
        mg+=MG[x];eg+=EG[x];mat+=MAT[x//64];phase+=PHASE[x//64]
        if x//64==5:wk=x%64
        if x//64==11:bk=(x%64)^56
    phase=min(phase,24)
    psq=(mg*phase+eg*(24-phase))//24
    ow=(wk//16*2+(wk%8)//4)*768
    ob=(bk//16*2+(bk%8)//4)*768
    for k in range(512):a[k]=b[k]=w[6144,k]
    for x in pcs:
        if x==768:break
        f=ow+x;g=ob+(((x+384)%768)^56)
        for k in range(512):
            a[k]+=w[f,k]
            b[k]+=w[g,k]
    head=(cnt-2)//4*1025
    total=np.int64(h[head+1024])*QA*QA
    for k in range(512):
        v=min(QA,max(0,a[k]));u=min(QA,max(0,b[k]))
        total+=v*v*h[head+side*512+k]+u*u*h[head+(side^1)*512+k]
    raw=(1-2*side)*psq+(total*CP_SCALE)//(QA*QA*QB)
    return raw,208+mat//120,cnt
@nb.njit
def fill(pcs,side,raw,n,X):
    bucket=(n-2)//4
    X[bucket]=1
    X[8+bucket]=raw/200.
    occ=np.uint64(0)
    bd=np.full(64,-1,np.int16)
    att=np.zeros((2,64),np.int16)
    for x in pcs:
        if x==768:break
        r=(((x+384)%768)^56) if side else x
        q=r%64
        X[16+r]=1
        occ|=np.uint64(1)<<np.uint64(q)
        bd[q]=r//64
    for x in pcs:
        if x==768:break
        r=(((x+384)%768)^56) if side else x
        s=r%64;p=r//64
        for j in range(28):
            q=TO[p,s,j]
            if q<0:break
            if BET[s,q]&occ:continue
            att[p//6,q]+=1
            if bd[q]>=0:X[784+p*12+bd[q]]+=1
            else:X[1024+p]+=1
    for x in pcs:
        if x==768:break
        r=(((x+384)%768)^56) if side else x
        s=r%64;p=r//64
        if att[1-p//6,s]:
            X[928+p*8+min(3,att[p//6,s])+4*int(att[1-p//6,s]>=2)]+=1
@nb.njit(parallel=True)
def build(rows,w,h):
    A=np.zeros((len(rows),1036),np.float32)
    V=np.empty((len(rows),3),np.int64)
    for i in nb.prange(len(rows)):
        pcs=rows[i,:32]
        side=rows[i,35]&1
        raw,mat,n=static(pcs,side,w,h)
        V[i,0]=raw;V[i,1]=mat;V[i,2]=n
        fill(pcs,side,raw,n,A[i])
    return A,V
def features(rows):
    return build(rows,z['w1'],z['w2'])
def check(fens):
    rows=np.full((len(fens),36),768,np.int16)
    for i,fen in enumerate(fens):
        b=chess.Board(fen)
        for j,(s,pc) in enumerate(b.piece_map().items()):
            rows[i,j]=(pc.piece_type-1+6*int(not pc.color))*64+s
        rows[i,35]=int(not b.turn)
    X,V=features(rows)
    for i,fen in enumerate(fens):
        b=chess.Board(fen)
        if not b.turn:b=b.mirror()
        ref=np.zeros(1036)
        for s,pc in b.piece_map().items():
            p=pc.piece_type-1+6*int(not pc.color)
            ref[16+p*64+s]=1
            for t in b.attacks(s):
                target=b.piece_at(t)
                if target:ref[784+p*12+target.piece_type-1+6*int(not target.color)]+=1
                else:ref[1024+p]+=1
            a=len(b.attackers(not pc.color,s))
            if a:ref[928+p*8+min(3,len(b.attackers(pc.color,s)))+4*int(a>=2)]+=1
        assert np.array_equal(ref[16:],X[i,16:]),i
    return X,V


import os,sys,random
HERE=os.path.dirname(os.path.abspath(__file__)); EVALDIR=os.path.dirname(HERE); ROOT=os.environ.get('SAGE_DIR',EVALDIR)
if ROOT not in sys.path: sys.path.insert(0,ROOT)
import numpy as np, chess
import sl_spec
def random_positions(n, seed=1, maxply=220, capture_bias=0.5):
    rng=random.Random(seed); out=[]
    while len(out)<n:
        b=chess.Board(); L=rng.randint(0,maxply)
        for _ in range(L):
            ms=list(b.legal_moves)
            if not ms: break
            caps=[m for m in ms if b.is_capture(m)]
            m=rng.choice(caps) if caps and rng.random()<capture_bias else rng.choice(ms)
            b.push(m)
        if b.is_game_over() : continue
        out.append(b.copy(stack=False))
    return out
def piece_list(b):
    pcs=[]
    for sq,p in b.piece_map().items():
        pcs.append((0 if p.color else 6)*64+(p.piece_type-1)*64+sq)
    return pcs
def ref_eval(b, z, pad_mode='once'):
    """Independent float reference from sl_spec.features/contract. Returns (baseline, nn_cp) stm-relative floats."""
    pcs=piece_list(b); n=len(pcs); P=pcs+[sl_spec.PAD]*(32-n)
    kings=[[b.king(chess.WHITE), b.king(chess.BLACK)]]
    stm=[0 if b.turn else 1]
    first,second,base,out=sl_spec.features([P],stm,kings,'sage')
    w1=z['w1'].astype(np.float64); w2=z['w2'].astype(np.float64); H=w1.shape[1]
    def acc(idx):
        idx=np.asarray(idx[0])
        if pad_mode=='once':
            return (w1[idx[idx!=6144]].sum(0)+w1[6144])/sl_spec.QA
        else:  # pad row per padded slot
            return w1[idx].sum(0)/sl_spec.QA
    a=np.clip(acc(first),0,1)**2; c=np.clip(acc(second),0,1)**2
    bk=int(out[0]); head=w2[bk*(2*H+1):(bk+1)*(2*H+1)]/sl_spec.QB
    nn=a@head[:H]+c@head[H:2*H]+head[2*H]
    return float(base[0]), sl_spec.CP_SCALE*nn
def post(result, b, wmat_bmat=None):
    """float version of zeval scaling (no mop-up)."""
    if wmat_bmat is None:
        vals={1:100,2:320,3:330,4:500,5:900,6:0}
        wmat_bmat=sum(vals[p.piece_type] for p in b.piece_map().values())
    r=result*(208+wmat_bmat//120)/256
    r=r-r*b.halfmove_clock/212
    return max(-20000,min(20000,r))

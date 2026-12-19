"""Portable independent integer inference for the T20 and T13 networks. No Numba imports."""
from pathlib import Path
import os,sys,json,hashlib,platform,time
for key in ('OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','OMP_NUM_THREADS','NUMEXPR_NUM_THREADS'):os.environ[key]='1'
import chess,numpy as np
R=Path(__file__).resolve().parent
D=R.parent
P=D/'net4-product1024'
F=D/'net4-width512-frontier'
C=D/'net4-width512-common'
S=D/'net4-width512-phase/Stage1/sample.json'
MODELS={'old':D/'net4-width512-fast/fast/weights.npz','product':D/'net4-product1024-export/engine/weights.npz'}
def read(p):return json.loads(p.read_bytes())
def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def save(name,data):
    with (R/name).open('x',encoding='utf-8',newline='\n') as f:json.dump(data,f,indent=1,allow_nan=False)
def inputs():
    files={P/'fast/run-4/verified.json':'283e5fecc342e3b465b7de7ab5ca7f031bcfb5d19b3670d65acfb6655e06e242',
           P/'test.json':'bc4ee21d3f80346a2cfe179212eb1bd0413b5d24d40b89c063f1bbaa0984e2f9',
           C/'final-hashes.json':'63d69eccf20ccb6bb5df52d5cb73964e6908e1cc0223a261d293db834847d874',
           F/'sha256.json':'7cc37a8ae6c2acdece683c45e384b0802273fbe18291ed894f1cd0db77fcb4e8',
           S:'51254dc2dbe9269616c6300ec576e4c0f423c29a31267cf63252a334065d4a42',
           MODELS['old']:'04384baf00ee8e6cd9b7362168939c95d9a13893fdc8fe68425a2a5cbdd01982',
           MODELS['product']:'b79b436f52db150db3ebed71172d80c88e9c16dee2babf6f78708534df212bd2'}
    for d,src,paths in [(C,'final-hashes.json',['screen.json','deep.json','summary.json']),
                        (F,'sha256.json',['scores.json','trace.json',*[f'sf{cap}-{k}.jsonl' for cap in [30000,120000] for k in range(6)]])]:
        manifest=read(d/src)
        for name in paths:files[d/name]=manifest[name]
    for p,v in files.items():assert sha(p)==v,p
    return {p.relative_to(D).as_posix():h for p,h in files.items()}

def prep(fen):
    b=chess.Board(fen)
    assert b.is_valid() and b.occupied.bit_count()>=7
    men=[64*(p.piece_type-1+6*int(not p.color))+sq for sq,p in b.piece_map().items()]
    return (men,b.king(True),b.king(False),int(not b.turn),b.halfmove_clock)

def feature(men,king,opp):
    if opp:
        men=[((x//64+6)%12)*64+((x%64)^56) for x in men]
        king^=56
    region=2*(king//16)+(king%8)//4
    return [v+region*768 for v in men]

def infer(z,board):
    men,wk,bk,black,half=board
    # bias lives in the final row of w1. Compute without floating point.
    w1=z['w1']
    head=z['w2'].reshape(8,1025)[(len(men)-2)//4]
    phase=min(24,sum((0,1,1,2,4,0)[i//64%6] for i in men))
    base=(phase*z['mg'][men].sum()+(24-phase)*z['eg'][men].sum())//24
    total=int(head[1024])*255*255
    for side,k in enumerate([wk,bk]):
        features=feature(men,k,side)
        a=np.clip(w1[-1]+w1[features].sum(axis=0,dtype=np.int32),0,255)
        offset=(side^black)*512
        total+=int((a[:512]*a[-512:]) @ head[offset:offset+512])
    raw=(-int(base) if black else int(base))+total*400//(255*255*4096)
    mat=sum((100,320,330,500,900,0)[i//64%6] for i in men)
    adj=raw*(208+mat//120)//256
    return max(-20000,min(20000,adj-adj*half//212))

class Deployed:
    def __init__(self):
        self.z={}
        self.cache={}
        for k,p in MODELS.items():
            with np.load(p,allow_pickle=False) as data:
                z={key:data[key] for key in ['w1','w2','mg','eg']}
            assert z['w1'].shape==(6145,512 if k=='old' else 1024)
            assert z['w1'].dtype==np.int16 and z['w2'].size==8200
            z['w2']=z['w2'].astype(np.int64)
            self.z[k]=z
    def both(self,fen):
        if fen not in self.cache:
            b=prep(fen)
            self.cache[fen]={k:infer(z,b) for k,z in self.z.items()}
        return self.cache[fen]
    def verify(self):
        v=read(P/'fast/run-4/verified.json')['scores']
        tests=read(P/'test.json')
        assert len(tests)==837
        for k,key in [('old','conventional512'),('product','product1024')]:
            a=v[key]
            assert sha(MODELS[k])==a['sha256']
            assert [self.both(t['fen'])[k] for t in tests]==a['per_row'],k
        return {'test_rows':len(tests),'models':len(self.z)}
if __name__=='__main__':
    print(len(inputs()))
    print(Deployed().verify())


"""Secondary paired evaluation differences by material. Previous run scores reused."""
import sys
from analyse import H,R,game,read,ci,sha,np,chess,json
from nnue_common import np_eval
import zboard
prev=R.parent/'net4-data-rebuild'
data=read(prev/'assessment/static.json')
assert sha(prev/'test.json')==sha(R/'test.json')
assert data['scores'][-1]['sha256']==sha(prev/'fast/run/epoch-4.npz')
pieces=np.full((len(game),32),768,dtype=np.int64)
kings=[]; side=[]; factor=[]; half=[]; mat=[]
for i,row in enumerate(game):
    b=chess.Board(row['fen'])
    p=[(piece.piece_type-1+6*int(not piece.color))*64+sq for sq,piece in b.piece_map().items()]
    pieces[i,:len(p)]=p
    side.append(int(not b.turn))
    kings.append([b.king(True),b.king(False)])
    half.append(b.halfmove_clock)
    mat.append(len(p))
    factor.append(208+sum(int(zboard.PIECE_VAL[q//64+1]) for q in p if q//64%6!=5)//120)
target=np.array([row['cp'] for row in game])
mat=np.array(mat)
sig=lambda x:1/(1+np.exp(-x/400))
result={}
for epoch in range(1,5):
    name=f'epoch-{epoch}.npz'
    ref=np.array(data['per_row'][name])
    model=R/'fast/run'/name
    status=read(R/'fast/run/status.json')
    z=dict(np.load(model,allow_pickle=False))
    assert json.loads(str(z['metadata']))['training']['recipe']==status['lock']
    y=np_eval(z,pieces,np.array(side),np.array(kings))*np.array(factor)//256
    y=np.clip(y-y*np.array(half)//212,-20000,20000)
    err=abs(y-target)
    base=abs(ref-target)
    d=err-base
    sq=(sig(y)-sig(target))**2
    if epoch==4:
        assert abs(err.mean()-status['engine_check']['mae'])<1e-10
        assert abs(sq.mean()-status['engine_check']['mse'])<1e-10
    buckets={}
    for lo,hi in [(7,12),(13,20),(21,32)]:
        mask=(mat>=lo)&(mat<=hi)
        buckets[f'{lo}-{hi}']=dict(n=int(mask.sum()),control_mae=float(base[mask].mean()),mirror_mae=float(err[mask].mean()))
    result[name]=dict(compact=sha(model),control_mae=float(base.mean()),mirror_mae=float(err.mean()),delta_abs=ci(d),
        delta_sigmoid_mse=ci(sq-(sig(ref)-sig(target))**2),by_material=buckets,mirror_cp=y.tolist())
print({k:v for k,v in result[name].items() if k!='mirror_cp'})
(H/'static.json').write_text(json.dumps(result,indent=1))

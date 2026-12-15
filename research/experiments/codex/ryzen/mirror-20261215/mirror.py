"""King-relative horizontal folding for training and expansion for unmodified Sage."""
import numpy as np,json,shutil
from pathlib import Path
ROOT=Path(__file__).resolve().parent
def check_inputs(t,d,v):
    x=v[:t.BATCH].clone()
    # Test each king square on each side with both side-to-move values.
    import torch
    a=torch.arange(t.BATCH,device=x.device)
    x[:,34]=((a%64)+((a//64%64)<<8)).short()
    x[:,35]=((x[:,35]&-2)|(a//4096%2)).short()
    rows=x.cpu().numpy()
    p=rows[:,:32].astype(np.int64)
    kings=np.stack((rows[:,34]&255,rows[:,34]>>8),1)
    stm=rows[:,35]&1
    u,w,_,bucket,*_=d.unpack(x)
    ref=t.nc.np_features(p,stm,kings,8)
    for actual,expected in zip((u,w,bucket),ref):
        assert np.array_equal(actual.cpu().numpy(),expected)
    mirrored=t.nc.np_features(np.where(p==768,768,p^7),stm,kings^7,8)
    assert all(np.array_equal(x,y) for x,y in zip(ref,mirrored))
    return dict(synthetic_rows=len(x),feature_slots=2*32*len(x),king_pairs=4096,mirror_invariant=True)
def expand(z):
    import nnue_common as nc
    folder=ROOT/'export'
    folder.mkdir(exist_ok=True)
    for name in ('zeval.py','zboard.py'):
        shutil.copyfile(ROOT/name,folder/name)
    m=json.loads(str(z['metadata']))
    m.update(contract=nc.contract_for(16,256),learned_regions=8,fold='horizontal per king after vertical orientation')
    src=z['w1']
    out=np.empty((12289,256),np.int16)
    for region in range(16):
        band,f=divmod(region,4)
        j=2*band+(0,1,1,0)[f]
        out[768*region:768*(region+1)]=src[j*768+(np.arange(768)^(7 if f>=2 else 0))]
    out[-1]=src[-1]
    assert np.array_equal(out[-1],z['b1'])
    path=folder/'weights.npz'
    np.savez(path,**dict(z,w1=out,metadata=np.array(json.dumps(m,sort_keys=True))))
    return path

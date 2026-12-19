"""Evaluate the exported, integer networks on the protected SF18 set."""
import hashlib, json
from pathlib import Path
import chess,numpy as np
def load_eval(path):
    import importlib.util, tempfile, shutil, os
    os.environ['SAGE_NUMBA_CACHE']='0'
    here=Path(__file__).resolve().parent
    with tempfile.TemporaryDirectory(dir=here) as tmp:
        p=Path(tmp)/'zeval.py'
        shutil.copyfile(here/'zeval.py',p)
        shutil.copyfile(path,p.with_name('weights.npz'))
        spec=importlib.util.spec_from_file_location('probe_'+Path(tmp).name,p)
        ze=importlib.util.module_from_spec(spec)
        spec.loader.exec_module(ze)
    import nnue_common as nc
    with np.load(path,allow_pickle=False) as z:
        kb=(z['w1'].shape[0]-1)//768
        contract=json.loads(str(z['metadata']))['contract']
        assert contract['king_buckets']==kb and contract['inputs']==kb*768
    assert np.array_equal(ze.KING_REGION,nc.region_np(np.arange(64),kb))
    assert all(ze.region(i,kb)==ze.KING_REGION[i] for i in range(64))
    return ze
def measure(path,test='test.json'):
    import zboard as zb
    ze=load_eval(path)
    import nnue_common as nc
    rows=json.loads(Path(test).read_bytes())
    z=dict(np.load(path,allow_pickle=False))
    z['w2']=np.ascontiguousarray(z['w2'],dtype=np.float64)
    assert np.array_equal(ze.KING_REGION,ze.king_region_table(str(path)))
    assert np.array_equal(z['mg'],nc.MG) and np.array_equal(z['eg'],nc.EG)
    bd,st,undo,hs=zb.new_state()
    acc=np.zeros((zb.MAX_PLY+2,2,z['w1'].shape[1]+16),np.int32)
    pcs=np.full((len(rows),32),768,dtype=np.int64)
    stm=[]; kings=[]; real=[]; factor=[]; half=[]
    for i,r in enumerate(rows):
        b=chess.Board(r['fen'])
        assert b.is_valid() and len(b.piece_map())>6 and not b.is_check()
        pieces=[(p.piece_type-1+6*int(not p.color))*64+sq for sq,p in b.piece_map().items()]
        pcs[i,:len(pieces)]=pieces
        stm.append(int(not b.turn))
        kings.append([b.king(True),b.king(False)])
        mat=sum(int(zb.PIECE_VAL[p//64+1]) for p in pieces if p//64%6!=5)
        factor.append(208+mat//120)
        half.append(b.halfmove_clock)
        zb.set_fen(bd,st,r['fen'])
        st[zb.ST_PLY]=0
        ze.nn_refresh(bd,acc,0,z['w1'],z['b1'])
        real.append(int(ze.evaluate(bd,st,1,ze.TBL_MG,ze.TBL_EG,acc,0,z['w1'],z['w2'],np.int32(z['b2']))))
    base=nc.np_eval(z,pcs,np.array(stm),np.array(kings))
    adj=base*np.array(factor)//256
    adj-=adj*np.array(half)//212
    assert np.array_equal(np.clip(adj,-20000,20000),real)
    target=np.array([r['cp'] for r in rows])
    err=np.abs(np.array(real)-target)
    sigmoid=lambda x:1/(1+np.exp(-np.asarray(x)/400))
    return dict(positions=len(rows),exact=len(real),sha256=hashlib.sha256(Path(path).read_bytes()).hexdigest(),
                mae=float(err.mean()),median_ae=float(np.median(err)),mse=float(np.mean((sigmoid(real)-sigmoid(target))**2)))
if __name__=='__main__':print(json.dumps(measure('weights.npz'),indent=2))


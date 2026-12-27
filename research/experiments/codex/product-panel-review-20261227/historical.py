"""Cross-reference with the prior Cross export and game replay. Requires old sources."""
from pathlib import Path
import os,json,hashlib
for k in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS'):os.environ[k]='1'
import numpy as np
R=Path(__file__).resolve().parent
D=R.parent
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_bytes())
def main():
    s=read(R/'sources.json')
    assert __debug__ and sha(R/'panels.npz')==s['outputs']
    prior=D/'net4-product-review12/cross.npz'
    assert sha(prior)=='7e9670bba547226fdc91b9430f90961b02b169536aa6095e109395bd1c54fb0d'
    live=D/'net4-product-transfer/scores.npz'
    assert s['inputs']['net4-product-transfer/scores.npz']==sha(live)
    with np.load(R/'panels.npz',allow_pickle=False) as z:data=dict(z)
    with np.load(prior,allow_pickle=False) as z:
        assert np.array_equal(z['cross'],data['scores'][s['order'].index('cross'),:204745])
    with np.load(live,allow_pickle=False) as z:
        assert np.array_equal(z['id'],data['decision_ids'])
        row=np.arange(len(z['id']))*2+204745
        assert np.array_equal(z['first_parent'].reshape(-1),data['scores'][s['order'].index('product'),204745:])
        m,q,r,v,d=z['tags'].astype(np.int64).T
        for name,mask,k in [('primary',q*r==1,0),('eligible',m>=7,0),('quiet_deep',q*r*d==1,1)]:
            old=np.stack((row,-z['prices'][:,k],z['groups'],m),axis=1)
            assert np.array_equal(old[mask],data[name])
    print('204745 previous Cross scores, 13526 Product game scores and all game prices matched.')
if __name__=='__main__':main()

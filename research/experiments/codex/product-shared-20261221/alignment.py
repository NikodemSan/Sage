"""Descriptive evidence for cross-region sharing in the frozen player. No refitting."""
from pathlib import Path
import hashlib
import json
import sys
import numpy as np

ROOT=Path(__file__).resolve().parent
HASH='b79b436f52db150db3ebed71172d80c88e9c16dee2babf6f78708534df212bd2'


def describe(w):
    # Remove each (region, piece type and relative colour)'s mean across squares.
    # Sharing material or freezing a common vector alone cannot produce this alignment.
    x=w-w.mean(axis=1,keepdims=True)
    power=(x*x).sum()
    signal=8*(x.mean(0)**2).sum()/power
    other=(x.sum(0,keepdims=True)-x)/7
    proj=2*(x*other).sum()-(other*other).sum()
    pairs=[]
    for i in range(8):
        for j in range(i):
            a,b=x[i],x[j]
            pairs.append(float((a*b).sum()/np.sqrt((a*a).sum()*(b*b).sum())))
    return dict(squares=x.shape[1],power=float(power),shared_fraction=float(signal),
                loo_error_reduction=float(proj/power),pair_cosines=pairs,
                mean_cosine=float(np.mean(pairs)))


def main(p):
    assert hashlib.sha256(p.read_bytes()).hexdigest()==HASH
    w=np.load(p,allow_pickle=False)['w1'][:-1].reshape(8,12,64,1024).astype(np.float64)
    labels=['own_'+k for k in 'PNBRQK']+['other_'+k for k in 'PNBRQK']
    rows={key:describe(w[:,i,8:56] if i%6==0 else w[:,i]) for i,key in enumerate(labels) if i!=5}
    all_power=sum(x['power'] for x in rows.values())
    pooled={k:sum(x['power']*x[k] for x in rows.values())/all_power
            for k in ('shared_fraction','loo_error_reduction')}
    out=dict(hash=HASH,by_piece=rows,pooled=pooled,
             mean_cosine=float(np.mean([x['mean_cosine'] for x in rows.values()])),
             permutation_expected_fraction=1/8,permutation_expected_loo_error_reduction=-1/7)
    print(pooled,[(k,round(x['mean_cosine'],3)) for k,x in rows.items()])
    dst=ROOT/'alignment.json'
    if dst.exists():
        ref=json.loads(dst.read_bytes())
        assert ref['hash']==HASH
        for k,x in rows.items():
            assert np.allclose(x['pair_cosines'],ref['by_piece'][k]['pair_cosines'],atol=1e-12,rtol=0)
    else:
        dst.write_text(json.dumps(out,indent=2,sort_keys=True,allow_nan=False)+'\n',
                       encoding='utf8',newline='\n')


if __name__=='__main__':
    main(Path(sys.argv[1]) if len(sys.argv)>1 else ROOT.parent/'net4-product1024/fast/run-4/epoch-4.npz')

"""Validate a nonzero export at every test root and legal child."""
import sys,os
from pathlib import Path
import hashlib,json
for name in ('OMP_NUM_THREADS','NUMBA_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS'):
    os.environ[name]='1'
import chess,numpy as np
from types import SimpleNamespace
import zeval as ze,zboard as zb,oracle

def verify(path):
    path=Path(path)
    with np.load(path,allow_pickle=False) as z:
        w=z['w1'].copy()
        assert np.any(w[6144:-1])
        e=SimpleNamespace(w1=w,w2=np.ascontiguousarray(z['w2'],dtype=np.float64),b1=z['b1'].copy(),b2=np.int32(z['b2']),
                          acc=np.zeros((ze.CACHE_BEGIN+ze.CACHE_SIZE//2,2,528),np.int32))
    fenlist=[r['fen'] for r in json.loads(Path('test.json').read_bytes())]
    assert len(fenlist)==837
    fenlist+=['r3k2r/8/8/8/8/8/8/R3K2R '+side+' KQkq - 0 1' for side in ('w','b')]
    fenlist+=['8/P6k/8/3pP3/8/8/6p1/K7 w - d6 0 40','3k4/8/8/8/8/8/8/3K4 w - - 0 1']
    counts=oracle.check(zb,ze,e,fenlist,use_noise=False)
    counts.update(legal=counts['queries']-2*len(fenlist),roots=len(fenlist))
    assert counts['legal']==23859
    return dict(compared=counts,weights=hashlib.sha256(path.read_bytes()).hexdigest())

if __name__=='__main__':
    row=verify(sys.argv[1])
    Path(sys.argv[2]).write_text(json.dumps(row,indent=2))
    print(row)

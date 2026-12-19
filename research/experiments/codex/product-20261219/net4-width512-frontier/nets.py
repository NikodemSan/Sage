from pathlib import Path
import os,sys,importlib.util,hashlib,json,platform
R=Path(__file__).resolve().parent
D=R.parent
sys.path.insert(0,str(R/'engine'))
os.environ.update(SAGE_NUMBA_CACHE='0',NUMBA_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1')
import numpy as np,chess,numba
import zeval,zboard as zb
from labels import fens,sf
def module(tag,f):
    spec=importlib.util.spec_from_file_location(tag,f)
    m=importlib.util.module_from_spec(spec)
    sys.modules[tag]=m
    spec.loader.exec_module(m)
    return m
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
fs=fens()
nets={'Net4':D/'sage-public-research/sage_epyc/weights.npz','E4':D/'net4-data-rebuild/fast/run/epoch-4.npz',
      '256':D/'net4-scale812/fast/run-4/epoch-4.npz','512':R/'engine/weights.npz',
      'Joint':D/'net4-width512-joint/fast/run-4/epoch-4.npz','K11':D/'net4-width512-k11/fast/run-4/epoch-4.npz'}
scores={}
meta=dict(python=platform.python_version(),numpy=np.__version__,numba=numba.__version__,chess=chess.__version__,sf=sha(sf),models={})
for name,path in nets.items():
    ze=zeval
    if name=='Joint':ze=module('joint',D/'net4-width512-joint/zeval.py')
    if name=='K11':ze=module('k11',D/'net4-width512-regions11/k11/zeval.py')
    z=dict(np.load(path,allow_pickle=False))
    assert np.array_equal(ze.KING_REGION,ze.king_region_table(str(path)))
    assert np.array_equal(z['mg'],ze.MG) and np.array_equal(z['eg'],ze.EG)
    w1=z['w1']
    w2=ze.pack(z) if name=='Joint' else np.ascontiguousarray(z['w2'],dtype=np.float64)
    bd,st,undo,hs=zb.new_state()
    acc=np.zeros((zb.MAX_PLY+2,2,w1.shape[1]+16),np.int32)
    vals=[]
    for fen in fs:
        zb.set_fen(bd,st,fen)
        st[zb.ST_PLY]=0
        ze.nn_refresh(bd,acc,0,w1,z['b1'])
        vals.append(int(ze.evaluate(bd,st,1,ze.TBL_MG,ze.TBL_EG,acc,0,w1,w2,np.int32(z['b2']))))
    meta['models'][name]=dict(path=path.relative_to(D).as_posix(),hash=sha(path),adapter=sha(Path(ze.__file__)),shape=w1.shape)
    scores[name]=vals
    print(name,vals[:3],flush=True)
raw=[c['raw'] for r in json.loads((R/'trace.json').read_bytes()) for p in r['pairs'] for c in p['children']]
assert raw==scores['512'][48:]
meta['files']={p.relative_to(D).as_posix():sha(p) for p in [*R.glob('*.py'),*R.glob('engine/*.py'),R/'trace.json',R/'PLAN.md',D/'net4-width512-regions11/roots.json',D/'net4-width512-regions11/counter8-verified.jsonl']}
(R/'meta.json').write_text(json.dumps(meta,indent=2))
(R/'scores.json').write_text(json.dumps(scores))

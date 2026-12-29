"""Release search on the saved histories. Reuse only the cache created by cold.py."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from build import R, ARMS, read, verify, sha, LIVE, HISTORIES
import time
import os


def load(kind):
    assert kind in ARMS and 'zengine' not in sys.modules
    lock=verify([kind])
    tag='cold-'+kind+'-'+str(sys.version_info.minor)
    folder=R/'staging'/tag
    cold=read(R/(tag+'.json'))
    assert cold['input']==lock and cold['script']==sha(R/'cold.py')
    for n,h in read(R/'inputs.json')['engines'][kind].items():
        assert cold['files'][n]==h==sha(folder/n)
    assert (folder/'numba').is_dir()
    os.environ['NUMBA_CACHE_DIR']=str(folder/'numba')
    sys.path.insert(0,str(folder))
    import zengine,zboard,zsearch,zeval,numpy,chess,numba,llvmlite
    for module in (zengine,zboard,zsearch,zeval):
        assert Path(module.__file__).resolve().parent==folder
    if 'zpaired.py' in cold['files']:
        import zpaired
        assert Path(zpaired.__file__).resolve().parent==folder and zpaired.AVX2
    assert hasattr(zsearch,'WORK_DTYPE')==('zpaired.py' in cold['files'])
    assert zsearch.TT_BITS==23 and zsearch.FAST_LEGAL and zsearch.CORRECTIONS
    e=zengine.Engine(str(folder/'weights.npz'))
    assert e.mode==1 and e.tt.nbytes==128*1024**2
    versions=dict(python=sys.version.split()[0],numpy=numpy.__version__,numba=numba.__version__,
                  chess=chess.__version__,llvmlite=llvmlite.__version__)
    assert cold['environment']==versions
    return e, versions


def cases():
    assert sha(LIVE/'cases.json')==HISTORIES
    items=read(LIVE/'cases.json')
    assert [r['slot'] for r in items]==list(range(328))
    return items

"""Read the locked reference and verify complete replay prefixes."""
from pathlib import Path
import sys,os,copy,hashlib,platform,ctypes
import build as local
from build import A,E,P,read,sha,bind,D
del sys.modules['build']
sys.path.insert(0,str(A))
import counterfactual as c
assert Path(c.__file__).parent==A
assert Path(sys.modules['build'].__file__).parent==D/'net4-product-search-audit'
assert sha(A/'counterfactual.py')==local.pins['counterfactual.py']
CPUS=c.CPUS
CAP=100000
def start(cpu):
    c.screen.config(cpu)
    c.TARGET=E
    seed=c.warm()
    import numpy as np,numba,zsearch,zengine
    assert seed.sinfo.size==32 and zengine.ANTI_REPEAT and zsearch.CORRECTIONS and zsearch.FAST_LEGAL
    assert 'SAGE_PARAMS' not in os.environ
    return seed,dict(host=platform.machine(),py=sys.version,numpy=np.__version__,numba=numba.__version__,chess=c.chess.__version__,
        params=zsearch.PARAMS,features=sys.modules['agent'].FEATURES)
def trace(e,d):
    import numpy as np
    gen=e.sinfo[5]
    e.tracing=True
    e.sinfo=np.zeros(32+CAP*36,dtype=np.int64)
    e.sinfo[5]=gen
    x=c.line(e,d)
    e.sinfo=e.sinfo[:32].copy()
    e.sinfo[12:]=0
    e.tracing=False
    passes=e.passes
    e.passes=[]
    assert passes and not x['stop'] and not x['rescue'] and not x['partial']
    assert passes[-1][0]['end']==x['observed']['nodes']
    return x,passes
def compare(x,d,h):
    assert h['ok'] and c.observed(d)==x['observed']
    assert dict(x,ply=d['ply'],ok=True)==h,(x,h)
def old(i):
    p=c.resultfile(i)
    assert sha(p)==read(A/'replay-files.json')[p.name]
    out=c.unpack(p)
    assert out['round']==i and out['lock']==local.pins['replay-lock.json']
    return {r['ply']:r for r in out['prefix']}
def smoke():
    import time
    t=time.monotonic()
    e,env=start(10)
    i,k=214,16
    g=read(A/'games.json')[i-1]
    h=old(i)
    data=[]
    for d in g['timeline']:
        if d['ply']>k:break
        if d['arm']!='trial' or d['tablebase']:continue
        if d['ply']==k:
            x,passes=trace(e,d)
            data.extend((v,len(rows)) for v,rows in passes)
            assert all(not v['stop'] and len(rows)==v['count'] for v,rows in passes)
        else:x=c.line(e,d)
        compare(x,d,h[d['ply']])
        e.push_own_move(e.last_move)
    assert data and data[-1][0]['end']==1138003
    print(env,flush=True)
    print(i,k,len(data),sum(n for v,n in data),h[k]['observed'],round(time.monotonic()-t,1),flush=True)
if __name__=='__main__':
    assert __debug__
    smoke()

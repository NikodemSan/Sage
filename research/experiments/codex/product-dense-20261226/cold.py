"""Check real agent import once in an empty cache with the packaged 3-4 man tables."""
from build import R,MAIN,verify,read,sha,persist
from resource_lane import pin
import os
from pathlib import Path
import shutil
import sys
import time


def memory():
    import ctypes as c
    class Counters(c.Structure):
        _fields_=[('size',c.c_uint32),('faults',c.c_uint32)]+[(f'v{j}',c.c_size_t) for j in range(9)]
    v=Counters()
    v.size=c.sizeof(v)
    assert c.WinDLL('psapi').GetProcessMemoryInfo(c.c_void_p(-1),c.byref(v),v.size)
    return dict(peak_working_set=v.v0,peak_commit=v.v7,private=v.v8)


def check(name):
    assert __debug__ and name in ('base','packed','dense')
    lane=pin(10,False)
    lock=verify([name])
    pins=read(MAIN/'provenance.json')['file_sha256']
    files=read(R/'inputs.json')['engines'][name].copy()
    tables={n:h for n,h in pins.items() if n.startswith('syzygy/')}
    assert len(tables)==70
    files.update(tables)
    tag='cold-'+name+'-'+str(sys.version_info.minor)
    p=R/'staging'/tag
    p.mkdir(parents=True)
    size=0
    for n,h in files.items():
        f=p/n
        f.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile((MAIN if n in tables else R/name)/n,f)
        assert sha(f)==h
        size+=f.stat().st_size
    assert size<50000000
    assert all(f.suffix not in ('.pyc','.nbc','.nbi') for f in p.rglob('*'))
    os.environ['NUMBA_CACHE_DIR']=str(p/'numba')
    sys.path.insert(0,str(p))
    t=time.perf_counter()
    import agent
    elapsed=time.perf_counter()-t
    assert Path(agent.__file__).resolve()==p/'agent.py'
    assert agent.TB is not None and agent.WEIGHTS==files['weights.npz']
    import chess, numpy, numba, llvmlite
    e=agent.ENGINE
    assert e.mode==1 and e.tt.nbytes==128*1024**2
    # One independent KQK root probe.
    b=chess.Board('7k/8/6K1/8/5Q2/8/8/8 w - - 0 1')
    assert b.is_valid() and agent.TB.probe_wdl(b)==2
    e.new_game()
    m,cp,depth=e.search(chess.STARTING_FEN,100000,100000,max_depth=10)
    assert chess.Board().parse_uci(m) and depth==10
    env=dict(python=sys.version.split()[0],numpy=numpy.__version__,numba=numba.__version__,
             chess=chess.__version__,llvmlite=llvmlite.__version__)
    persist(R/(tag+'.json'),dict(input=lock,script=sha(R/'cold.py'),lane=lane,name=name,
          seconds=elapsed,under_30_s=elapsed<30,runtime_bytes=size,files=files,
          environment=env,memory=memory(),check=[m,cp,depth,e.last_info['stats']['nodes']]))
    print(tag,env,'seconds',elapsed,'bytes',size,m,cp,depth)


if __name__=='__main__':
    check(sys.argv[1])

"""Check real agent import once in an empty cache with the packaged 3-4 man tables."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from build import R,MAIN,verify,read,sha,persist,ARMS,LIVE,materialize
from resource_lane import pin
import os
import shutil
import time


def memory():
    import ctypes as c
    class Counters(c.Structure):
        _fields_=[('size',c.c_uint32),('faults',c.c_uint32)]+[(f'v{j}',c.c_size_t) for j in range(9)]
    v=Counters()
    v.size=c.sizeof(v)
    assert c.WinDLL('psapi').GetProcessMemoryInfo(c.c_void_p(-1),c.byref(v),v.size)
    return dict(peak_working_set=v.v0,peak_commit=v.v7,private=v.v8)


def sequence(e):
    import chess, zboard
    from play import clean,cases
    # Consecutive positions from archived games. Preserve TT, history,
    # generation and played positions between calls in each sequence.
    records=[]
    items=cases()
    for slot in [0,37,104,219,292,327]:
        b=chess.Board()
        e.new_game()
        line=items[slot]['history']
        for i,u in enumerate(line):
            if i>=max(len(line)-8,0):
                m,cp,d=e.search(b.fen(),1000000,1000000,max_depth=10,allow_rescue=False)
                assert b.parse_uci(m) and e.st[zboard.ST_PLY]==0
                assert e.game_hashes[-1]==int(zboard.compute_hash(e.bd,e.st))
                assert not e.last_info['fallback'] and not e.last_info['stats']['stop']
                records.append(dict(slot=slot,ply=i,search=clean(m,cp,d,{'partial_iteration_used':False} | e.last_info)))
            b.push_uci(u)
        assert b.fen()==items[slot]['fen']
    return records

def check(name):
    assert __debug__ and name in ARMS
    lane=pin(10,False)
    size,files=materialize(name)
    lock=verify([name])
    packed=True
    assert sum(f.startswith('syzygy/') for f in files)==70
    tag='cold-'+name+'-'+str(sys.version_info.minor)
    p=R/'staging'/tag
    os.environ['NUMBA_CACHE_DIR']=str(p/'numba')
    sys.path.insert(0,str(p))
    t=time.perf_counter()
    import agent
    elapsed=time.perf_counter()-t
    assert Path(agent.__file__).resolve()==p/'agent.py'
    import zengine,zsearch,zeval,zboard,sl_spec
    assert all(Path(m.__file__).resolve().parent==p for m in (zengine,zsearch,zeval,zboard,sl_spec))
    if packed:
        import zpaired
        assert Path(zpaired.__file__).parent==p and zpaired.AVX2
    assert hasattr(zsearch,'WORK_DTYPE')==packed
    assert agent.TB is not None and agent.WEIGHTS==files['weights.npz']
    import chess, numpy, numba, llvmlite
    e=agent.ENGINE
    assert e.w1.shape==(6145,1024)
    assert e.mode==1 and e.tt.nbytes==128*1024**2
    # One independent KQK root probe.
    b=chess.Board('7k/8/6K1/8/5Q2/8/8/8 w - - 0 1')
    assert b.is_valid() and agent.TB.probe_wdl(b)==2
    e.new_game()
    m,cp,depth=e.search(chess.STARTING_FEN,100000,100000,max_depth=10)
    assert chess.Board().parse_uci(m) and depth==10
    env=dict(python=sys.version.split()[0],numpy=numpy.__version__,numba=numba.__version__,
             chess=chess.__version__,llvmlite=llvmlite.__version__)
    check=[m,cp,depth,e.last_info['stats']['nodes']]
    assert check==['e2e4',41,10,14973]
    consecutive=sequence(e)
    if 'arena' in name:
        for k in ('w1','w2','acc'):
            x=getattr(e,k)
            assert x.flags.c_contiguous and numpy.shares_memory(x,e._work[k])
        # Two owners must be independent, including on a later network load.
        other=zengine.Engine()
        title=other.search(chess.STARTING_FEN,100000,100000,max_depth=4,allow_rescue=False)
        assert chess.Board().parse_uci(title[0])
        other.load_nnue(str(p/'weights.npz'))
        for k in ('w1','w2','acc'):
            assert not numpy.shares_memory(getattr(other,k),getattr(e,k))
        assert numpy.array_equal(e.w1,other.w1) and numpy.array_equal(e.w2,other.w2)
        del other
    mem=memory()
    assert len(consecutive)>=40 and max(mem.values())<2000000000
    persist(R/(tag+'.json'),dict(input=lock,script=sha(R/'cold.py'),lane=lane,name=name,
          seconds=elapsed,under_30_s=elapsed<30,runtime_bytes=size,files=files,
          environment=env,check=check,consecutive=consecutive,memory=mem))
    print(tag,env,'seconds',elapsed,'bytes',size,m,cp,depth)


if __name__=='__main__':
    check(sys.argv[1])

"""Check real agent import once in an empty cache with the packaged 3-4 man tables."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from build import R,verify,read,sha,persist,ARMS,materialize,player,W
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


def check(name):
    assert __debug__ and name in ARMS
    lane=pin(10,False)
    size,files=materialize(name)
    lock=verify([name])
    inputs=read(R/'inputs.json')
    packed=inputs['arm']=='trial'
    tag='cold-'+name+'-12'
    p=player(name)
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
    assert agent.TB is not None and agent.WEIGHTS==W
    if name!='base':
        import zpolicy,policy_core,geometry
        assert all(Path(m.__file__).resolve().parent==p for m in (zpolicy,policy_core,geometry))
        assert zsearch.guide is zpolicy.guide
    else:
        assert not hasattr(zsearch,'guide')
    import chess, numpy, numba, llvmlite
    e=agent.ENGINE
    assert e.mode==1 and e.tt.nbytes==128*1024**2
    # One independent KQK root probe.
    b=chess.Board('7k/8/6K1/8/5Q2/8/8/8 w - - 0 1')
    assert b.is_valid() and agent.TB.probe_wdl(b)==2
    e.new_game()
    m,cp,depth=e.search(chess.STARTING_FEN,100000,100000,max_depth=4)
    shallow=[m,cp,depth,e.last_info['stats']['nodes']]
    assert chess.Board().parse_uci(m) and depth==4
    e.new_game()
    m,cp,depth=e.search(chess.STARTING_FEN,100000,100000,max_depth=10)
    assert chess.Board().parse_uci(m) and depth==10
    env=dict(python=sys.version.split()[0],numpy=numpy.__version__,numba=numba.__version__,
             chess=chess.__version__,llvmlite=llvmlite.__version__)
    check=[m,cp,depth,e.last_info['stats']['nodes']]
    if name=='base':
        assert check==['e2e4',41,10,14973]
    else:
        assert shallow==read(R/'cold-base-12.json')['shallow']
    assert not e.last_info['stats']['stop'] and not e.last_info['fallback']
    b=chess.Board('r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R b KQkq - 0 1')
    e.new_game()
    reply=agent.get_move(b.fen(),30000)
    assert b.parse_uci(reply) and not e.last_info['fallback']
    api=dict(move=reply,depth=e.last_info['depth'],clock=30000,ms=e.last_info['elapsed_ms'])
    assert api['ms']<30000
    mem=memory()
    assert max(mem.values())<2000000000
    persist(R/(tag+'.json'),dict(input=lock,script=sha(R/'cold.py'),lane=lane,name=name,
          seconds=elapsed,under_30_s=elapsed<30,runtime_bytes=size,files=files,
          environment=env,check=check,shallow=shallow,api=api,memory=mem))
    print(tag,env,'seconds',elapsed,'bytes',size,m,cp,depth)


if __name__=='__main__':
    check(sys.argv[1])

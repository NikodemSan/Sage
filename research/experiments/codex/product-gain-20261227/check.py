"""Check the scoring rule, memory, legal searches and reset."""
import ctypes as c
import os
from pathlib import Path
import sys
import time
sys.path.insert(0, str(Path(__file__).resolve().parent))
from build import R, MAIN, sha, read, save

def arithmetic():
    import zsearch as z
    # Loss of turn in the child score. Large gains and losses must saturate.
    checks=0
    for raw in (-18000,-410,0,410,18000):
        for gain,expected in [(-1000,-240),(-112,-240),(-64,-96),(-33,-3),
                              (-32,0),(-12,0),(0,0),(1,3),(79,237),(80,240),(1000,240)]:
            assert z.quiet_credit(raw,-raw-gain)==expected
            checks+=1
    return checks


def memory():
    class Counters(c.Structure):
        _fields_=[('size',c.c_uint32),('faults',c.c_uint32)]+[(f'v{j}',c.c_size_t) for j in range(9)]
    v=Counters()
    v.size=c.sizeof(v)
    assert c.WinDLL('psapi').GetProcessMemoryInfo(c.c_void_p(-1),c.byref(v),v.size)
    return dict(peak_working_set=v.v0, peak_commit=v.v7, private=v.v8)


def check(kind):
    assert __debug__ and sys.version_info[:3] == (3,12,10)
    for key in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMBA_NUM_THREADS'):
        os.environ[key] = '1'
    assert not any(k.startswith('SAGE_') for k in os.environ)
    assert c.WinDLL('kernel32').SetProcessAffinityMask(c.c_void_p(-1),c.c_size_t(1<<10))
    manifest = R/(kind+'.json')
    record = read(manifest)
    folder = R/kind
    assert all(sha(folder/n)==h for n,h in record['trial'].items())
    assert all(sha(R/n)==h for n,h in record['scripts'].items())
    casefile = MAIN/'testing/product1024-fixtures.json'
    assert sha(casefile)=='63797efb51363f7f1677186399a177ef49088f0887ca8870dd2eaFA3dd72db9f'.lower()
    cases = read(casefile)['fixtures']
    cache = R/('cold-'+kind)
    cache.mkdir()
    os.environ['NUMBA_CACHE_DIR'] = str(cache)
    sys.path.insert(0,str(folder))
    start=time.perf_counter()
    import agent
    elapsed=time.perf_counter()-start
    import chess, numba, numpy, llvmlite, zsearch, zengine, zboard, zeval
    for mod in (agent,zboard,zsearch,zengine,zeval):
        assert Path(mod.__file__).resolve().parent==folder
    e=agent.ENGINE
    assert agent.WEIGHTS==record['control']['weights.npz']==record['trial']['weights.npz']
    assert e.tt.nbytes==128*1024**2 and e.ss.shape==(zsearch.SS_ROWS,5)
    assert agent.TB.probe_wdl(chess.Board('7k/8/6K1/8/5Q2/8/8/8 w - - 0 1'))==2
    updates = arithmetic()
    results=[]
    for case in cases:
        e.new_game()
        assert not e.history.any()
        pos=chess.Board()
        for move in case['history']:
            e.set_position(pos.fen())
            pos.push_uci(move)
        assert pos.fen()==case['fen']
        move,score,depth=e.search(pos.fen(),1000000,1000000,max_depth=12,allow_rescue=False)
        assert pos.parse_uci(move) and not e.last_info['fallback'] and not e.last_info['stats']['stop']
        live=e.ss[zsearch.SS_OFF+1:,zsearch.SS_RAW]
        nonzero=int(numpy.count_nonzero((live!=zsearch.EVAL_NONE)&(live!=0)))
        assert int(numpy.abs(e.history).max())<=zsearch.HIST_MAX
        results.append(dict(case=case['id'],move=move,score=int(score),depth=int(depth),
                            nodes=int(e.last_info['stats']['nodes']),active=nonzero))
    assert sum(r['active']>0 for r in results)>=12
    peak=memory()
    passed=elapsed<30 and max(peak.values())<2000000000 and record['size']<50000000
    report=dict(spec=sha(manifest),startup=elapsed,bytes=record['size'],peak=peak,
                cases=sha(casefile),arithmetic=updates,results=results,
                cpu=10,python=sys.version.split()[0],numpy=numpy.__version__,numba=numba.__version__,
                chess=chess.__version__,llvmlite=llvmlite.__version__,passed=passed)
    save(R/('check-'+kind+'.json'),report)
    print('startup',elapsed,'peak',peak,'updates',updates,'pass',passed)
    assert passed


if __name__=='__main__':
    check(*sys.argv[1:])

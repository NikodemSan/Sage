"""Focused checks of formation keys and the bounded online residual update."""
import ctypes as c
import os
from pathlib import Path
import random
import sys
import time
sys.path.insert(0, str(Path(__file__).resolve().parent))
from build import R, MAIN, sha, read, save

CASES = (
    'r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1',
    'r3k2r/8/8/8/8/8/8/R3K2R b KQkq - 0 1',
    '4k3/8/8/2Pp4/8/8/8/4K3 w - d6 0 2',
    '4k3/8/8/8/2pP4/8/8/4K3 b - d3 0 2',
    '1r2k3/P7/8/8/8/8/7p/4K1R1 w - - 0 1',
    '1r2k3/P7/8/8/8/8/7p/4K1R1 b - - 0 1',
    '4r1k1/8/8/8/8/8/4B3/4K3 w - - 0 1',
)


def state_test(fens):
    import chess, numpy as np, zboard as b
    count = dict(moves=0, rejected=0, castles=0, promotions=0, ep=0, null=0)
    bd, st, undo, hs = b.new_state()
    buf = np.empty(256, np.int32)

    def compare(pos):
        fields = [0, 0]
        for sq, piece in pos.piece_map().items():
            if piece.piece_type == chess.PAWN:
                continue
            color = int(piece.color == chess.BLACK)
            code = piece.piece_type + 6 * color
            fields[color] ^= int(b.Z_PIECE[code, 21 + sq % 8 + 10 * (sq // 8)]) & 16383
        assert int(st[b.ST_FORM]) == fields[0] + 16384 * fields[1]
        assert hs[st[b.ST_PLY]] == b.compute_hash(bd, st)

    for fen in fens:
        pos = chess.Board(fen)
        assert pos.is_valid()
        b.set_fen(bd, st, fen)
        st[b.ST_HISTLEN] = 0
        hs[0] = b.compute_hash(bd, st)
        compare(pos)
        old = bd.copy(), st.copy()
        actual = set()
        for i in range(b.gen_moves(bd, st, buf, False)):
            m = int(buf[i])
            if b.make_move(bd, st, undo, hs, m):
                move = pos.parse_uci(b.move_to_uci(m))
                actual.add(move)
                count['moves'] += 1
                count['castles'] += int(pos.is_castling(move))
                count['ep'] += int(pos.is_en_passant(move))
                count['promotions'] += int(bool(move.promotion))
                pos.push(move)
                compare(pos)
                if not pos.is_check():
                    b.make_null(bd, st, undo, hs)
                    pos.push(chess.Move.null())
                    compare(pos)
                    b.unmake_null(st, undo)
                    pos.pop()
                    compare(pos)
                    count['null'] += 1
                pos.pop()
                b.unmake_move(bd, st, undo, m)
            else:
                count['rejected'] += 1
            assert np.array_equal(bd, old[0]) and np.array_equal(st, old[1])
        assert actual == set(pos.legal_moves)
    assert all(count.values()) and count['castles'] >= 4 and count['promotions'] >= 16
    return count


def arithmetic():
    import numpy as np, zsearch as s
    rng = random.Random(27122623)
    a = np.zeros((2, 3*16384), np.int32)
    prior = {}
    count = 4096
    for n in range(count):
        side, depth = rng.randrange(2), rng.randrange(1, 30)
        # Frequently revisit the same indices and exercise both clamps.
        x,y,z = (rng.choice([0, 1, 16383, rng.randrange(16384)]) for _ in range(3))
        key = x + 16384*y + (16384**2)*z
        raw = rng.randint(-30000, 30000)
        diff = rng.randint(-10000, 10000)
        idx = [(side,x), (side,16384+y), (side,32768+z)]
        p,u,v = [prior.get(i,0) for i in idx]
        value = raw + (p+u+v)//256
        assert s.corrected(a,side,key,raw) == max(-28999,min(28999,value))
        w = min(16,depth+1)
        p = max(-16384,min(16384,p + ((diff*256-p)*w)//256))
        err = max(-32768,min(32768,diff*256-p-u-v))
        step = int(abs(err*w)/128 + .5) * (-1 if err < 0 else 1)
        prior[idx[0]] = p
        prior[idx[1]] = max(-8192,min(8192,u+step))
        prior[idx[2]] = max(-8192,min(8192,v+step))
        s.corr_update(a,side,key,diff,depth)
        assert all(a[k] == prior[k] for k in idx)
    assert np.count_nonzero(a)==sum(v!=0 for v in prior.values())
    return count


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
    assert e.tt.nbytes==128*1024**2 and e.corr.shape==(2,49152)
    assert agent.TB.probe_wdl(chess.Board('7k/8/6K1/8/5Q2/8/8/8 w - - 0 1'))==2
    special = state_test(list(CASES)+[v['fen'] for v in cases])
    updates = arithmetic()
    results=[]
    for case in cases:
        e.new_game()
        assert not e.corr.any()
        pos=chess.Board()
        for move in case['history']:
            e.set_position(pos.fen())
            pos.push_uci(move)
        assert pos.fen()==case['fen']
        move,score,depth=e.search(pos.fen(),1000000,1000000,max_depth=12,allow_rescue=False)
        assert pos.parse_uci(move) and not e.last_info['fallback'] and not e.last_info['stats']['stop']
        nonzero=[int(numpy.count_nonzero(group)) for group in numpy.split(e.corr,3,axis=1)]
        results.append(dict(case=case['id'],move=move,score=int(score),depth=int(depth),
                            nodes=int(e.last_info['stats']['nodes']),active=nonzero))
    assert all(sum(r['active'][i] for r in results)>0 for i in range(3))
    peak=memory()
    passed=elapsed<30 and max(peak.values())<2000000000 and record['size']<50000000
    report=dict(spec=sha(manifest),startup=elapsed,bytes=record['size'],peak=peak,
                cases=sha(casefile),arithmetic=updates,special=special,results=results,
                cpu=10,python=sys.version.split()[0],numpy=numpy.__version__,numba=numba.__version__,
                chess=chess.__version__,llvmlite=llvmlite.__version__,passed=passed)
    save(R/('check-'+kind+'.json'),report)
    print('startup',elapsed,'peak',peak,'updates',updates,special,'pass',passed)
    assert passed


if __name__=='__main__':
    check(*sys.argv[1:])

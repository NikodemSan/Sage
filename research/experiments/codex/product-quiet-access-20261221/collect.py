"""Independent root, fork, and legal-move checks for Product quiet alternatives."""
import ctypes
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time
from build import CPU, HEAD, PROBE, R, STRIDE, read, save, sha


def pins():
    manifest = read(R/'inputs.json')
    assert manifest['cpus'] == list(CPU)
    for name, h in manifest['local'].items():
        assert sha(R/name) == h, name


def path(t):
    return R/'rows'/('%s%03d' % (t['group'], t['slot']))


def rebuild(e, sample, t):
    import chess, zboard as zb, zsearch as zs
    b = chess.Board()
    e.sample_mode = sample
    e.tt.fill(0)
    for u in t['history']:
        zb.set_fen(e.bd, e.st, b.fen())
        e.game_hashes.append(int(zb.compute_hash(e.bd, e.st)))
        b.push_uci(u)
    assert b.fen() == t['fen']
    move, score, depth = e.search(t['fen'], 1000000, 1000000, max_depth=64, allow_rescue=False)
    info = e.last_info
    clean = dict(move=move, score_cp=int(score), depth=int(depth), stats=info['stats'],
                 partial=bool(info['partial_iteration_used']), nodes=info['stats']['nodes'],
                 iterations=[{k:v for k,v in a.items() if k!='ms'} for a in info['iterations']])
    assert clean == t['expected'], (t['slot'], sample, clean)
    assert not info['fallback'] and not info['anti_repeat']['triggered']
    assert e.st[zb.ST_PLY] == 0 and len(e.game_hashes) == b.ply()+1 and b.parse_uci(move)
    assert zb.compute_hash(e.bd, e.st) == e.game_hashes[-1] and e.tt[zs.JBASE] == 0
    h = hashlib.sha256()
    for arr in [e.sinfo[:12],e.tt[:zs.JBASE],*(getattr(e,k) for k in
                'corr history cont killers caphist ss counter bd st hs undo acc mvbuf scbuf sbuf'.split())]:
        h.update(memoryview(arr))
    return h.hexdigest()


def sq(i):
    f = i%10-1
    r = i//10-2
    assert 0 <= f < 8 and 0 <= r < 8
    return f + 8*r


def move(chess, m):
    return chess.Move(sq(m & 127), sq((m>>7)&127))


def check_board(g):
    import chess
    r = list(map(int, g[0]))
    b = chess.Board(None)
    b.turn = r[4] == 0
    for i in range(64):
        p = (r[14+i//16] >> (4*(i%16))) & 15
        if p:
            assert 1 <= p <= 12
            b.set_piece_at(i, chess.Piece(1+(p-1)%6, p <= 6))
    for k, pos in enumerate((chess.H1,chess.A1,chess.H8,chess.A8)):
        if (r[18]>>k)&1:
            b.castling_rights |= chess.BB_SQUARES[pos]
    b.ep_square = sq(r[38]) if r[38] > 0 else None
    assert b.is_valid() and not b.is_check() and len(b.piece_map()) == r[10], b.fen()
    legal = {m for m in b.legal_moves if not m.promotion and not b.is_capture(m)}
    if r[11] and not (r[11] & ((1<<17) | (7<<14))):
        legal.discard(move(chess, r[11]))
    assert len(legal) == len(g), (b.fen(), legal, g[:,19])
    for row in g:
        m = move(chess, int(row[19]))
        legal.remove(m)
        assert int(row[20]) == b.piece_type_at(m.from_square) + 6*r[4]
        assert b.gives_check(m) == bool(row[26])
    assert not legal


def inspect(x, legal):
    import numpy as np
    assert x.ndim == 2 and x.shape[1] == STRIDE and x.dtype == np.int64
    assert len(x) > 0 and (np.diff(x[:,39]) >= 0).all()
    starts = np.flatnonzero(np.r_[True, np.diff(x[:,39])!=0])
    sizes = np.diff(np.r_[starts,len(x)])
    assert (x[:,19] != x[:,11]).all() and (x[:,19] & ((1<<17)|(7<<14)) == 0).all()
    assert (abs(x[:,7]) <= 600).all() and np.isin(x[:,3],[3,4,5,6]).all()
    assert np.isin(x[:,31],[0,1,2,3]).all()
    for col in (*range(19),35,36,37,38,39):
        assert np.array_equal(x[:,col], np.repeat(x[starts,col],sizes))
    later = np.ones(len(x)-1,bool)
    later[starts[1:]-1] = False
    assert (np.diff(x[:,21])[later]>0).all() and (np.diff(x[:,22])[later]<=0).all()
    first = x[starts]
    eq = (first[:,31]==2) & (first[:,34]==0) & (first[:,28]>=0)
    assert np.array_equal(first[eq,27:29], first[eq,32:34]), 'full scout changed'
    assert np.all(x[:,28] >= -250000) and np.all(x[:,30] >= -250000)
    assert np.all(x[x[:,31]==3,36]==0)
    if legal:
        for i,n in zip(starts,sizes):
            check_board(x[i:i+n])
    return dict(nonempty=len(starts), actions=len(x), aligned=int(eq.sum()),
                at_cap=int((x[:,[28,30]]<0).sum()), complete=int(first[:,36].sum()),
                fork_nodes=int(np.abs(x[:,[28,30]]).sum()))


def worker(cpu, phase):
    assert cpu in CPU
    handle = ctypes.c_void_p(-1)
    assert ctypes.windll.kernel32.SetProcessAffinityMask(handle, 1<<cpu)
    assert ctypes.windll.kernel32.SetPriorityClass(handle, 0x4000)
    for name in list(os.environ):
        if name.startswith('SAGE_'):
            del os.environ[name]
    os.environ.update(SAGE_NUMBA_CACHE='0', NUMBA_NUM_THREADS='1', OPENBLAS_NUM_THREADS='1',
                      OMP_NUM_THREADS='1', MKL_NUM_THREADS='1')
    sys.path.insert(0,str(PROBE))
    import chess, numba, numpy as np, zengine, zsearch
    assert Path(zsearch.__file__).resolve() == PROBE/'zsearch.py'
    assert zsearch.JBASE == 16777216 and zsearch.HEADER == HEAD and zsearch.STRIDE == STRIDE
    assert sys.version_info[:3] == (3,14,2) and (chess.__version__,numba.__version__,np.__version__) == ('1.11.2','0.64.0','2.4.3')
    environment = dict(cpu=cpu, priority='below normal', python=sys.version, chess=chess.__version__,
                       numba=numba.__version__, numpy=np.__version__, control_tt_bytes=8*zsearch.JBASE,
                       parameters=zsearch.PARAMS, manifest=sha(R/'inputs.json'))
    env = R/('env-%d.json'%cpu)
    if env.exists():
        assert read(env) == environment
    else:
        save(env, environment)
    cases = read(R/'roots.json')
    for t in cases[CPU.index(cpu)::len(CPU)]:
        if phase == 'check' and t['slot']>=6:
            break
        stem = path(t)
        archive = stem.with_suffix('.npz')
        meta = stem.with_suffix('.json')
        if meta.exists():
            saved = read(meta)
            assert saved['sha'] == sha(archive) and saved['manifest'] == sha(R/'inputs.json')
            continue
        rec = dict(slot=t['slot'], group=t['group'], nodes=t['expected']['nodes'], cpu=cpu, manifest=sha(R/'inputs.json'))
        start = time.monotonic()
        for sample in ([0,1,2] if t['slot'] < 6 else [0,1]):
            e = zengine.Engine(str(PROBE/'weights.npz'))
            assert e.mode == 1 and e.w1.shape == (6145,1024)
            state = rebuild(e, sample, t)
            a,b,c,d = map(int,e.sinfo[14:18])
            if sample == 0:
                assert a == b == c == d == 0
                rec.update(state=state, control_seconds=time.monotonic()-start)
            else:
                assert rec['state'] == state, ('persistent state changed', t['slot'])
                x = e.sinfo[HEAD:HEAD+STRIDE*b].reshape(b,STRIDE)
                if sample == 1:
                    checked = inspect(x, t['slot'] < 6)
                    assert d == checked['fork_nodes'] and a >= c >= checked['nonempty']
                    rec.update(**checked, eligible=a, sampled=c)
                    rows = x.copy()
                else:
                    assert np.array_equal(x, rows), 'order of the two depths affected a label'
                    rec.update(reversed_depths_identical=True)
            del e
        with archive.open('xb') as f:
            np.savez_compressed(f,x=rows)
        rec.update(seconds=time.monotonic()-start, sha=sha(archive))
        save(meta,rec)
        print(t['slot'],rec['nonempty'],rec['aligned'],rec['actions'],rec['at_cap'],round(rec['seconds'],3),flush=True)


def verify(phase):
    import numpy as np
    rows = []
    for t in read(R/'roots.json')[:6 if phase=='check' else 360]:
        stem = path(t)
        meta = read(stem.with_suffix('.json'))
        assert meta['slot'] == t['slot'] and meta['manifest'] == sha(R/'inputs.json')
        assert meta['group'] == t['group'] and meta['sha'] == sha(stem.with_suffix('.npz'))
        assert meta['nodes'] == 163840 and (t['slot']>=6 or meta['reversed_depths_identical'])
        with np.load(stem.with_suffix('.npz'),allow_pickle=False) as data:
            assert all(meta[k]==v for k,v in inspect(data['x'],phase=='all').items())
        rows.append(meta)
    keys = 'eligible sampled nonempty actions aligned at_cap complete fork_nodes nodes'.split()
    out = {g:{k:sum(r[k] for r in rows if r['group']==g) for k in keys} for g in ['A','B']}
    print(json.dumps(out))
    assert out['A']['aligned'] > 0
    return dict(groups=out, logs=rows, manifest=sha(R/'inputs.json'))


def main(phase):
    pins()
    assert phase in ('check','all') and not (R/(phase+'.json')).exists()
    if phase=='all':
        assert read(R/'check.json')['manifest']==sha(R/'inputs.json')
    start = time.monotonic()
    with (R/(phase+'.log')).open('a',encoding='utf8') as log:
        procs = [subprocess.Popen([sys.executable,'-B','-u',__file__,phase,str(cpu)],
                creationflags=subprocess.CREATE_NO_WINDOW,stdout=log,stderr=log) for cpu in CPU]
        codes = [p.wait() for p in procs]
    print('exit',codes,'elapsed',round(time.monotonic()-start,3),flush=True)
    assert not any(codes), 'read the phase log'
    pins()
    result = verify(phase)
    result.update(elapsed=time.monotonic()-start)
    save(R/(phase+'.json'),result)


if __name__ == '__main__':
    assert __debug__
    if len(sys.argv) == 3:
        worker(int(sys.argv[2]),sys.argv[1])
    else:
        main(sys.argv[1])

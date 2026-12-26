"""Reconstruct the observation-only search. Supply a byte-exact Product release."""
from pathlib import Path
import hashlib, json, sys, os, ctypes

R=Path(__file__).resolve().parent
W=R.parent
BASE=Path(os.getenv('PRODUCT_DIR',W/'net4-product-integer/base')).resolve()
INPUT=Path(os.getenv('PROBE_DIR',W/'net4-sibling-labels')).resolve()
TRACE=R/'observed'
SF=Path(os.getenv('STOCKFISH_EXE',W/'net4-search-scaling-inputs/stockfish/stockfish-windows-x86-64-avx2.exe')).resolve()
ORIGINAL={
'agent.py':'0288add27b5706df18dde1eafaa40fd1edfcb5f7fed691fa83d603c7a67dc8e0',
'sl_spec.py':'b1d2c314d56a04937975e1ba6fcc5259d96510f3c2913c48d370b1e5e176cc8b',
'weights.npz':'b79b436f52db150db3ebed71172d80c88e9c16dee2babf6f78708534df212bd2',
'zboard.py':'ff52f3d09f74cad08c609f5f0abb7a5abec1d1aef21b28a053c0be8b9a04b85f',
'zengine.py':'48f0fc92af63c32ef8f9fbc97abd69bda30d86019e51909dbc066bae453fcb86',
'zeval.py':'59f7232437bc20324edab8d663e38e6c66bfd6a061e0fd9ce94a0969fc8c8e1c',
'zsearch.py':'917bce6faf8e4e142fc9c5ef4f472b21986529c0e5dae66dd7799e7346334762'}
TEACHER='c86215fa1977d53b82ed854540a4c7b025be4cd042276c85ba3de53fb9118911'
PROBES='945695a62928e0531f3ec491fe6a0512f9bdda7f148f0408bfdab804bf64d769'
QUALITY='4a65429994157959a4a9712daa1aea825f0002e197e47d340f806c007180c232'
if not __debug__:raise RuntimeError('Run with checks enabled.')

def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()

def read(p):
    return json.loads(p.read_bytes())

def emit(p,b):
    p.parent.mkdir(parents=True,exist_ok=True)
    if not p.exists():
        with p.open('xb') as f:f.write(b)
    assert p.read_bytes()==b,p.name

def save(p,o):
    emit(p,(json.dumps(o,sort_keys=True,allow_nan=False)+'\n').encode())

def clean(k):
    if os.name=='nt':
        assert ctypes.windll.kernel32.SetProcessAffinityMask(ctypes.c_void_p(-1),1<<(2*k))
    for name in list(os.environ):
        if name.startswith('SAGE_'):del os.environ[name]
    os.environ.update(OMP_NUM_THREADS='1',MKL_NUM_THREADS='1',NUMBA_NUM_THREADS='1',
                      OPENBLAS_NUM_THREADS='1',SAGE_NUMBA_CACHE='0')

def traced(s):
    # Rows contain length (negative if absent), raw, corrected, number of
    # qsearch moves, then the accepted path in reverse order, all in sinfo.
    assert s.count('SI_SIZE = 12')==1
    s=s.replace('SI_SIZE = 12','SI_SIZE = 12 + 128 * 128')
    init='    ply = st[ST_PLY]\n    if CORRECTIONS and common_dead_material'
    assert s.count(init)==2
    s=s.replace(init,'''    ply = st[ST_PLY]
    obs_row = 12 + 128 * ply
    sinfo[obs_row] = -1
    if CORRECTIONS and common_dead_material''')
    a,b=s.split('def qsearch(')
    q,n=b.split('def negamax(')
    assert q.count('            stand = tt_score')==1
    q=q.replace('            stand = tt_score','''            stand = tt_score
        elif pv_node and stand > alpha and stand < beta:
            sinfo[obs_row] = 0
            sinfo[obs_row+1] = raw
            sinfo[obs_row+2] = stand
            sinfo[obs_row+3] = 0''')
    def move(src,cap):
        needle='                best_move = m\n                alpha = score'
        assert src.count(needle)==1
        check='pv_node' if cap else 'pv_node and stage == 2'
        extra=1 if cap else 0
        return src.replace(needle,needle+f'''
                if pv_node:
                    sinfo[obs_row] = -1
                    obs_len = sinfo[obs_row+128]
                    if {check} and score < beta and 0 <= obs_len < 120:
                        sinfo[obs_row] = obs_len + 1
                        for obs_j in range(1,4+obs_len):
                            sinfo[obs_row+obs_j] = sinfo[obs_row+128+obs_j]
                        sinfo[obs_row+3] += {extra}
                        sinfo[obs_row+4+obs_len] = m''')
    return a+'def qsearch('+move(q,True)+'def negamax('+move(n,False)

def manifest():
    assert sha(INPUT/'probes.json')==PROBES and sha(INPUT/'quality/ok.json')==QUALITY
    assert sha(SF)==TEACHER
    assert {n:sha(BASE/n) for n in ORIGINAL}==ORIGINAL
    assert not (BASE/'params.json').exists() and not (TRACE/'params.json').exists()
    for n in ORIGINAL:
        b=(BASE/n).read_bytes()
        if n=='zsearch.py':
            b=traced(b.decode().replace('\r\n','\n')).encode()
            compile(b,n,'exec')
        emit(TRACE/n,b)
    return dict(release='f2d6dcae460be3047e4a1b96d6ddf2e575b484b0',original=ORIGINAL,
                observed={n:sha(TRACE/n) for n in ORIGINAL},teacher=TEACHER,quality=QUALITY,
                probes=PROBES,code={n:sha(R/n) for n in ('PLAN.md','build.py','worker.py','run.py','measure.py')})

if __name__=='__main__':
    lock=manifest()
    save(R/'inputs.json',lock)
    print(lock['observed']['zsearch.py'])

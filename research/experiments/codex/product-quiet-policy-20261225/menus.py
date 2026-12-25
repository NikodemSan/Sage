"""Known parent inputs only. No original play or child labels enter keys()."""
import os
for k in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMBA_NUM_THREADS'):
    os.environ[k] = '1'
import hashlib
import json
from pathlib import Path
import platform
import numpy as np
import numba
from quiet import attacks, keys, WIDTHS, SIZE

R = Path(__file__).resolve().parent
Q = R.parent / 'product-quiet-access-20261221'
if not Q.is_dir():
    Q = R.parent / 'net4-product-quiet-access'


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def read(p):
    return json.loads(p.read_bytes())


def store(p, d):
    data = (json.dumps(d, indent=2, sort_keys=True, allow_nan=False)+'\n').encode()
    if p.exists():
        assert p.read_bytes() == data, p
    else:
        with p.open('xb') as f:
            f.write(data)


def source(names):
    return {s: sha(R/s) for s in names.split()}


def roots(tag):
    assert sha(Q/'all.json') == '3201218db6649ee2179982129f1833be4e84854c5d1e239bba6c5aa882392a80'
    assert sha(Q/'opportunity.json') == '49e2d6a81a3c42af250996c127bbaba6615ef3da7fc94d6f5241c70dfd37886e'
    assert read(Q/'opportunity.json')['fit_one_predictor']
    rec = read(Q/'all.json')['logs']
    assert tag in ('A','B') and len(rec) == 360
    for slot in (range(240) if tag == 'A' else range(240,360)):
        e = rec[slot]
        p = Q / 'rows' / ('%s%03d.npz' % (tag,slot))
        assert slot == e['slot'] and e['group'] == tag and sha(p) == e['sha']
        with np.load(p,allow_pickle=False) as ar:
            x = ar['x']
        assert x.shape == (e['actions'],40) and x.dtype == np.int64
        yield slot, x


@numba.njit(cache=True)
def extract(x):
    bd = np.full(120, -1, np.int8)
    a = np.empty(240, np.int16)
    out = np.empty((len(x),len(WIDTHS)), np.int16)
    king = 0
    for i in range(len(x)):
        v = x[i]
        side = v[4]
        if i == 0 or v[39] != x[i-1,39]:
            king = 0
            count = 0
            for j in range(64):
                p = (v[14+j//16] >> ((j%16)*4)) & 15
                sq = 21+j%8+(j//8)*10
                assert 0 <= p <= 12
                bd[sq] = p
                if p:
                    count += 1
                if p == 12 - side*6:
                    king = sq
            assert count == v[10] and king != 0
            attacks(bd, a)
        m = v[19]
        fr = m & 127
        to = (m >> 7) & 127
        assert bd[fr] == v[20] and 1 <= bd[fr]-side*6 <= 6 and bd[to] == 0
        assert (m & ((1<<17) | (7<<14))) == 0
        h, c1, c2 = v[23], v[24], v[25]
        assert max(abs(h), abs(c1), abs(c2)) <= 16384
        t = keys(bd, a, side, king, v[10], v[13], m, v[22], h, c1, c2)
        for k in range(len(t)):
            out[i,k] = t[k]
    return out


def features(x):
    f = extract(x)
    if len(x):
        ends = np.cumsum(WIDTHS)
        assert (f.min(0) >= ends-WIDTHS).all() and (f.max(0) < ends).all()
        # A direct check must also be a real check. Discovered checks and
        # checks delivered by the rook in a castle need not be predicted.
        assert np.all(x[(f[:,12]-752)%7 == 6,26])
    return f


def menu(x):
    start = np.flatnonzero(np.r_[True,x[:-1,39]!=x[1:,39]]) if len(x) else np.empty(0,np.int64)
    size = np.diff(np.r_[start,len(x)])
    if len(x):
        assert (x[start,36] == np.maximum.reduceat(x[:,36],start)).all()
        assert (x[start,36] == np.minimum.reduceat(x[:,36],start)).all()
        assert (np.diff(x[:,39]) >= 0).all()
    valid = ((size >= 2) & (x[start,36] != 0)
             & ~np.logical_or.reduceat((x[:,28]<0) | (x[:,30]<0),start))
    left, right = x[:,27]>x[:,7], x[:,29]>x[:,7]
    return start, size, valid, left & right, ~left & ~right


def env():
    return dict(python=platform.python_version(),numpy=np.__version__,numba=numba.__version__)

"""Build one isolated search change on a fully specified Product player."""
from pathlib import Path
import hashlib
import json
import sys

R = Path(__file__).resolve().parent
D = R.parent
MAIN = D/'sage-main-product'
DENSE = D/'net4-product-dense-choices'
BASE = 'b79b436f52db150db3ebed71172d80c88e9c16dee2babf6f78708534df212bd2'
EIGHT = '63ade73e27df9f834624c9fdfc5683bb655efaff8f1e210ab07524cdf7042a85'
CHANGED = ['zboard.py', 'zengine.py', 'zsearch.py']


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def put(path, data):
    path.parent.mkdir(exist_ok=True, parents=True)
    if not path.exists():
        with path.open('xb') as out:
            out.write(data)
    assert path.read_bytes() == data, path.name


def save(path, obj):
    put(path, (json.dumps(obj, sort_keys=True, indent=1, allow_nan=False)+'\n').encode())


def once(text, source, replacement):
    assert text.count(source) == 1, source
    return text.replace(source, replacement)


def board(s):
    s = once(s, 'int32[MAX_PLY, 4]  captured piece, castle rights, ep square, halfmove counter',
             'int32[MAX_PLY + 2, 10]  capture, rights, ep, halfmove, pawn key, occupancy and formation')
    s = once(s, 'ST_PAWN_KEY = 8', '''ST_PAWN_KEY = 8
# The two 14-bit fields are correction indices, never position identities.
ST_FORM = 13
FORM_BITS = 14''')
    pos = s.index('Z_CASTLE = _rng')
    s = s[:pos]+'''# Pawn and empty rows stay zero. Moving one side only touches its own field.
Z_FORM = np.zeros((13, 120), dtype=np.int32)
for _p in range(1, 13):
    if _p not in (WP, BP):
        Z_FORM[_p] = (Z_PIECE[_p] & ((1 << FORM_BITS) - 1)) << (FORM_BITS if _p >= BP else 0)
CASTLE_FORM_XOR = np.zeros(120, dtype=np.int32)
for _dest, _rook, _fr, _to in ((27, WR, 28, 26), (23, WR, 21, 24),
                               (97, BR, 98, 96), (93, BR, 91, 94)):
    CASTLE_FORM_XOR[_dest] = Z_FORM[_rook, _fr] ^ Z_FORM[_rook, _to]

'''+s[pos:]
    s = once(s, '(MAX_PLY + 2, 9)', '(MAX_PLY + 2, 10)')
    s = once(s, '    pawn_key = 0\n', '    pawn_key = 0\n    st[ST_FORM] = 0\n')
    s = once(s, '                square = SQ120[rank * 8 + f]',
             '                square = SQ120[rank * 8 + f]\n                st[ST_FORM] ^= Z_FORM[p, square]')
    s = once(s, '    st[ST_PAWN_KEY] = undo[ply, 4]',
             '    st[ST_PAWN_KEY] = undo[ply, 4]\n    st[ST_FORM] = undo[ply, 9]')
    s = once(s, '    undo[ply, 4] = pawn_key',
             '    undo[ply, 4] = pawn_key\n    undo[ply, 9] = st[ST_FORM]')
    return once(s, '    if m & F_CASTLE:\n        st[ours + OCC_WORD[to]] ^= CASTLE_OCC_XOR[to]',
                '''    # Use the final occupant for promotion. An en passant victim is a pawn.
    st[ST_FORM] ^= Z_FORM[p, fr] ^ Z_FORM[cap, to] ^ Z_FORM[bd[to], to]
    if m & F_CASTLE:
        st[ST_FORM] ^= CASTLE_FORM_XOR[to]
        st[ours + OCC_WORD[to]] ^= CASTLE_OCC_XOR[to]''')


def search(s):
    s = once(s, 'PAWN_KEY_MASK, ST_PAWN_KEY,', 'PAWN_KEY_MASK, ST_PAWN_KEY, ST_FORM, FORM_BITS,')
    s = once(s, 'CORR_SIZE = 16384', '''CORR_SIZE = 16384
assert CORR_SIZE == 1 << FORM_BITS''')
    s = once(s, 'CORR_GRAIN = 256', 'CORR_GRAIN = 256\nFORM_LIMIT = 32 * CORR_GRAIN')
    s = once(s, '    v = raw + corr[side, pkey & (CORR_SIZE - 1)] // CORR_GRAIN',
             '''    mask = CORR_SIZE - 1
    p = corr[side, pkey & mask]
    a = corr[side, CORR_SIZE + ((pkey >> FORM_BITS) & mask)]
    b = corr[side, 2 * CORR_SIZE + (pkey >> (2 * FORM_BITS))]
    v = raw + (np.int64(p) + a + b) // CORR_GRAIN''')
    s = once(s, '    corr[side, i] = v',
             '''    # The original pawn update is independent. Learn the error left after
    # that update once, split equally between the two formations. Short-lived
    # placements can adapt faster. Bound the influence of tactical outliers.
    corr[side, i] = v
    j = CORR_SIZE + ((pkey >> FORM_BITS) & (CORR_SIZE - 1))
    k = 2 * CORR_SIZE + (pkey >> (2 * FORM_BITS))
    a, b = np.int64(corr[side, j]), np.int64(corr[side, k])
    residual = diff * CORR_GRAIN - v - a - b
    magnitude = min(abs(residual), 128 * CORR_GRAIN)
    step = (magnitude * w + 64) // 128
    if residual < 0:
        step = -step
    corr[side, j] = max(-FORM_LIMIT, min(FORM_LIMIT, a + step))
    corr[side, k] = max(-FORM_LIMIT, min(FORM_LIMIT, b + step))''')
    key = '(np.int64(st[ST_FORM]) << FORM_BITS) | (st[ST_PAWN_KEY] & (CORR_SIZE - 1))'
    s = once(s, '        stand = corrected(corr, side, st[ST_PAWN_KEY], raw)',
             '        pkey = '+key+'\n        stand = corrected(corr, side, pkey, raw)')
    return once(s, '        pkey = st[ST_PAWN_KEY]\n', '        pkey = '+key+'\n')


def engine(s):
    return once(s, '(2, zs.CORR_SIZE)', '(2, 3 * zs.CORR_SIZE)')


def source(kind):
    if kind == 'product':
        manifest = MAIN/'provenance.json'
        assert sha(manifest) == '7f42f493f574c84a15066cab4307e7aff2867e7a08e540f83d08bf471331dc63'
        pins = read(manifest)['file_sha256']
        assert pins['weights.npz'] == BASE
        return MAIN, pins
    assert kind == 'dense'
    manifest = DENSE/'cold-12.json'
    assert sha(manifest) == '19def10fe845d88c46f8f3d98c5c8be49891796d3c5ed3dd2badc6b95888a59b'
    pins = read(manifest)['files']
    assert pins['weights.npz'] == EIGHT
    return DENSE/'stage/12', pins


def build(kind):
    root, pins = source(kind)
    assert all(sha(root/n) == h for n, h in pins.items())
    transforms = dict(zip(CHANGED, (board, engine, search), strict=True))
    manifest = {}
    for n, h in pins.items():
        data = (root/n).read_bytes()
        if n in transforms:
            data = transforms[n](data.decode()).encode()
            compile(data, n, 'exec')
        put(R/kind/n, data)
        manifest[n] = sha(R/kind/n)
    assert sorted(k for k in manifest if pins[k] != manifest[k]) == CHANGED
    size = sum((R/kind/n).stat().st_size for n in pins)
    assert size < 50_000_000
    specs = dict(source=kind, control=pins, trial=manifest, size=size,
                 scripts={n:sha(R/n) for n in ('build.py','check.py','PLAN.md')})
    save(R/(kind+'.json'), specs)
    print(kind, size, sha(R/(kind+'.json')))


if __name__ == '__main__':
    assert __debug__
    build(*sys.argv[1:])

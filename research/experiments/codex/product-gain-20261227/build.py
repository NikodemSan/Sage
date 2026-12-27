"""Build one isolated search change on a fully specified Product player."""
from pathlib import Path
import hashlib
import json
import sys

R = Path(__file__).resolve().parent
D = R.parent
MAIN = D/'sage-main-product'
BASE = 'b79b436f52db150db3ebed71172d80c88e9c16dee2babf6f78708534df212bd2'
CHANGED = ['zengine.py', 'zsearch.py']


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


def engine(s):
    return once(s, 'self.ss = np.zeros((zs.SS_ROWS, 4), dtype=np.int64)',
                'self.ss = np.zeros((zs.SS_ROWS, 5), dtype=np.int64)')


def search(s):
    s=once(s,'SS_EVAL, SS_PT, SS_EXCL, SS_DEXT = 0, 1, 2, 3',
             'SS_EVAL, SS_PT, SS_EXCL, SS_DEXT, SS_RAW = 0, 1, 2, 3, 4')
    s=once(s,'# Correction history: running average',"""@njit(cache=False, inline='always')
def quiet_credit(before, after):
    # Both raw values use the side to move. Small losses can be the tempo alone.
    gain = -before - after
    if gain > 0:
        return min(240, 3 * gain)
    if gain < -32:
        return max(-240, 3 * (gain + 32))
    return 0


# Correction history: running average""")
    s=once(s,'        ss[row, SS_EVAL] = static_eval\n',
             '        ss[row, SS_EVAL] = static_eval\n        ss[row, SS_RAW] = raw\n')
    s=once(s,'        score = 0\n        while True:',"""        # One observation per edge, even if PVS searches it up to three times.
        # TT cutoffs, qsearch and check evasions leave this slot empty.
        ss[row + 1, SS_RAW] = EVAL_NONE
        score = 0
        while True:""")
    marker='        if score > best:\n            best = score\n            if score > alpha:\n                best_move = m\n                alpha = score\n                if is_root:'
    return once(s,marker,"""        if is_quiet and raw != EVAL_NONE and ss[row + 1, SS_RAW] != EVAL_NONE:
            credit = quiet_credit(raw, ss[row + 1, SS_RAW])
            if credit != 0:
                hist_update(history, side, fr * 120 + to, credit)
"""+marker)


def source(kind):
    assert kind == 'product'
    manifest = MAIN/'provenance.json'
    assert sha(manifest) == '7f42f493f574c84a15066cab4307e7aff2867e7a08e540f83d08bf471331dc63'
    pins = read(manifest)['file_sha256']
    assert pins['weights.npz'] == BASE
    return MAIN, pins


def build(kind):
    root, pins = source(kind)
    assert all(sha(root/n) == h for n, h in pins.items())
    transforms = dict(zip(CHANGED, (engine, search), strict=True))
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

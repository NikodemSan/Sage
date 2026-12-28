"""Build one isolated search change on a fully specified Product player."""
from pathlib import Path
import hashlib
import json
import sys

R = Path(__file__).resolve().parent
D = R.parent
MAIN = D/'sage-main-product'
BASE = 'b79b436f52db150db3ebed71172d80c88e9c16dee2babf6f78708534df212bd2'
CHANGED = ['zsearch.py']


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


def search(s):
    s=once(s,'SI_SIZE = 12','SI_RECHECK_LONG, SI_RECHECK_SHORT = 12, 13\nSI_SIZE = 14')
    s=once(s,'# Correction history: running average',"""@njit(cache=False, inline='always')
def recheck_delta(depth, red, best, score, spent, pv, checking):
    # Called only for a reduced move that raised alpha below the root.
    if depth < 4 or abs(best) >= MATE_BOUND or abs(score) >= MATE_BOUND:
        return 0
    gap = score - best
    if gap > 40 + 2 * depth and spent < 4:
        return 1
    if gap <= 8 and red >= 2 and not pv and not checking:
        return -1
    return 0


# Correction history: running average""")
    s=once(s,'        score = 0\n        while True:',
             '        adjust = 0\n        score = 0\n        while True:')
    s=once(s,"""            elif stage == 1:
                c_cut = not cut_node
            else:
                c_alpha = -beta""","""            elif stage == 1:
                c_depth += adjust
                c_cut = not cut_node
            else:
                if adjust > 0:
                    ss[row + 1, SS_DEXT] -= 1
                c_alpha = -beta""")
    return once(s,"""            if stage == 0:
                stage = 1""","""            if stage == 0:
                if not is_root and not incheck and excluded == 0:
                    adjust = recheck_delta(depth, red, best, score,
                                           ss[row + 1, SS_DEXT], pv_node, gives_check)
                    if adjust > 0:
                        ss[row + 1, SS_DEXT] += 1
                        sinfo[SI_RECHECK_LONG] += 1
                    elif adjust < 0:
                        sinfo[SI_RECHECK_SHORT] += 1
                stage = 1""")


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
    transforms = dict(zip(CHANGED, (search,), strict=True))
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

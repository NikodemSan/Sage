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
    fit = read(R/'coefficients.json')
    import numpy as np
    w = np.array(fit['coefficients'], np.int16)
    assert w.shape == (761,) and hashlib.sha256(w.tobytes()).hexdigest() == fit['table_sha256']
    assert read(R/'diagnostic.json')['code']['coefficients.json'] == sha(R/'coefficients.json')
    assert all(sha(R/n) == h for n,h in fit['code'].items())
    core = (R/'quiet.py').read_text().split('from numba import njit\n')[1]
    core = core.replace('WIDTHS = ', '_LEAD_WIDTHS = ').replace('SIZE = sum(WIDTHS)','_LEAD_SIZE = sum(_LEAD_WIDTHS)')
    core += '\n\n_LEAD_WEIGHTS = np.array([\n'
    for i in range(0,len(w),16):
        core += '    '+', '.join(str(int(x)) for x in w[i:i+16])+',\n'
    core += '], np.int16)\n\n\n'+(R/'rank.py').read_text()
    s = once(s,'SI_SIZE = 12','SI_LEAD = 12\nSI_SIZE = 13')
    s = once(s,'# Correction history: running average',core+'\n\n# Correction history: running average')
    s = once(s,'    alpha_orig = alpha',"""    alpha_orig = alpha
    lead_wait = (not is_root and not pv_node and not incheck and excluded == 0
                 and 3 <= depth <= 6 and abs(alpha) <= 600 and beta == alpha+1)""")
    return once(s,'        move_score = sc[i]',"""        if lead_wait and -49152 <= sc[i] <= 49152:
            lead_wait = False
            if i+1 < n:
                enemy_king = st[ST_KSQ_B] if side == WHITE else st[ST_KSQ_W]
                first = lead_index(bd, mv, sc, i, n, side, enemy_king, prev_pt, prev2_pt)
                if first != i:
                    # Above ordinary history, below killers and counters. Keep LMR credit intact.
                    sc[first] = 60000
                    sinfo[SI_LEAD] += 1
                    m = pick_next(bd, mv, sc, n, i, sbuf)
        move_score = sc[i]""")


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
                 scripts={n:sha(R/n) for n in ('build.py','check.py','PLAN.md','quiet.py','rank.py','coefficients.json','diagnostic.json')})
    save(R/(kind+'.json'), specs)
    print(kind, size, sha(R/(kind+'.json')))


if __name__ == '__main__':
    assert __debug__
    build(*sys.argv[1:])

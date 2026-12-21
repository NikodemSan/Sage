"""Freeze independent historical controls and generate only a diagnostic copy."""
import gzip
import hashlib
import json
import random
import re
import shutil
from pathlib import Path
import insert

R = Path(__file__).resolve().parent
BASE = R.parent / 'sage-main-product'
PROBE = R / 'probe'
SOURCE = '67a5bf6a0152e6b7a0d98f78da6f1cadf2104038'
PANEL = '62938c8d962f67ac233b6fe869c91da104f67dabddb7f56c7b244483b9de04b4'
STARTS = '896dd52dae6f74d30fc35d48907cd4bddacbba8b8894bb2852f8b8288faeaeea'
WEIGHTS = 'b79b436f52db150db3ebed71172d80c88e9c16dee2babf6f78708534df212bd2'
CPU = (0, 2, 4, 6, 8, 10)
HEAD = 32
STRIDE = 40


def sha(p):
    with p.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def read(p):
    return json.loads(p.read_bytes())


def save(p, value):
    with p.open('x', encoding='utf8', newline='\n') as f:
        json.dump(value, f, sort_keys=True, indent=1, allow_nan=False)
        f.write('\n')


def splice(s, before, after):
    assert s.count(before) == 1, before
    return s.replace(before, after)


def patch(engine, search):
    e = splice(engine, 'self.tt = np.zeros(2 * size, dtype=np.int64)',
               'self.tt = np.zeros(zs.JBASE + 3*1000000 + 1, dtype=np.int64)')
    e = splice(e, '        self.sinfo[:] = 0',
               '        self.sinfo[:] = 0\n        self.sinfo[12] = 163840\n        self.sinfo[13] = self.sample_mode')
    z = splice(search, 'SI_SIZE = 12', 'JBASE = 2*TT_SIZE\nHEADER = 32\nSTRIDE = 40\nSI_SIZE = HEADER + STRIDE*40000')
    z = splice(z, '    ST_HISTLEN, ST_KSQ_B', '    ST_CASTLE, ST_EP, ST_HISTLEN, ST_KSQ_B')
    k = z.index('@fixed', z.index('SC_SKIPPED ='))
    z = z[:k] + insert.JOURNAL + z[k:]
    write = '    tt[2 * idx] = (key & KEY_HI) | (raw_eval & 0xFFFF)'
    z = splice(z, write, '    record_write(tt, 2*idx, tt[2*idx], old)\n' + write)
    z = splice(z, '    sinfo[SI_CHECK] += 1',
               '    if sinfo[SI_NODES] >= sinfo[12]:\n        sinfo[SI_STOP] = 1\n        return\n    sinfo[SI_CHECK] += 1')
    z = splice(z, 'def hist_update(table, i, j, bonus):',
               'def hist_update(table, i, j, bonus, tt, tag):\n    record_write(tt, tag, i*65536+j, table[i,j])')
    for tid, name in enumerate(('history', 'cont', 'caphist'), start=1):
        pattern = rf'(\bhist_update\({name}, [^\n]+bonus)\)'
        z, n = re.subn(pattern, rf'\1, tt, -{tid})', z)
        assert n == (2, 4, 2)[tid-1], (name, n)
    c = '            corr_update(corr, side, pkey, best - raw, depth)'
    z = splice(z, c, '            ci = pkey & (CORR_SIZE-1)\n            record_write(tt, -4, side*65536+ci, corr[side,ci])\n'+c)
    a, s = z.split('def negamax(', 1)
    for marker, snippet in [
        ('    for i in range(n):', insert.SETUP),
        ('        sc[i] = SC_SKIPPED', insert.FORK),
        ('        unmake_move(bd, st, undo, m)\n        if sinfo[SI_STOP]:', insert.AFTER),
        ('    if legal == 0:', insert.DONE)
    ]:
        s = splice(s, marker, snippet + '\n' + marker)
    z = a + 'def negamax(' + s
    compile(z, 'zsearch.py', 'exec')
    compile(e, 'zengine.py', 'exec')
    return e, z


def roots():
    import chess
    # Also accepts the losslessly compressed GitHub panel.
    path = R.parent / 'net4-product-search-audit' / 'search.jsonl'
    data = path.read_bytes() if path.is_file() else gzip.decompress(Path(str(path)+'.gz').read_bytes())
    assert hashlib.sha256(data).hexdigest() == PANEL
    audit = R.parent / 'net4-product-shared-games' / 'opening-audit.json'
    assert sha(audit) == STARTS
    selected = [x for x in read(audit)['audit'] if x['selected']]
    starts = {tuple(x['fen'].split()[:4]) for x in selected}
    games = {x['game'] for x in selected}
    assert len(games) == len(starts) == 300
    original = list(map(json.loads, data.splitlines()))
    assert len(original) == len({r['game'] for r in original}) == 720
    keep = []
    for r in original:
        if r['control']['nodes'] != 163840 or r['game'] in games:
            continue
        b = chess.Board()
        for u in r['history'][:16]:
            b.push_uci(u)
        if tuple(b.fen().split()[:4]) in starts:
            continue
        for u in r['history'][16:]:
            b.push_uci(u)
        assert b.fen() == r['fen']
        t = {k:r[k] for k in ('id','game','fen','history','pieces','eco')}
        c = r['control']
        t['expected'] = {k:c[k] for k in ('depth','move','nodes','partial','score_cp','stats')}
        t['expected']['iterations'] = [{k:v for k,v in it.items() if k!='ms'} for it in c['iterations']]
        keep.append(t)
    assert len(keep) == 688
    random.Random(21122653).shuffle(keep)
    for j, t in enumerate(keep):
        t['slot'] = j
        t['group'] = 'A' if j < 240 else 'B' if j < 360 else 'reserve'
    return keep


def main():
    assert sha(BASE/'provenance.json') == '7f42f493f574c84a15066cab4307e7aff2867e7a08e540f83d08bf471331dc63'
    pins = read(BASE/'provenance.json')['file_sha256']
    assert len(pins) == 77 and pins['weights.npz'] == WEIGHTS
    names = 'agent.py zsearch.py zboard.py zeval.py zengine.py sl_spec.py weights.npz'.split()
    assert all(sha(BASE/f) == pins[f] for f in names)
    candidates = roots()
    engine, search = patch(*((BASE/f).read_text('utf8') for f in ('zengine.py', 'zsearch.py')))
    PROBE.mkdir()
    for name in names:
        if name in ('zengine.py','zsearch.py'):
            (PROBE/name).write_text(engine if name=='zengine.py' else search, encoding='utf8', newline='\n')
        else:
            shutil.copyfile(BASE/name, PROBE/name)
    (R/'rows').mkdir()
    save(R/'roots.json', candidates[:360])
    save(R/'reserve.json', [r['id'] for r in candidates[360:]])
    local = {f:sha(R/f) for f in ['PLAN.md','build.py','insert.py','collect.py','roots.json','reserve.json']}
    local.update({'probe/'+k:sha(PROBE/k) for k in names})
    save(R/'inputs.json', dict(source=SOURCE, control={f:pins[f] for f in names}, panel=PANEL,
                               blocked_starts=STARTS, cpus=CPU, local=local))
    print(len(candidates), len(candidates[:360]), sha(R/'inputs.json'))


if __name__ == '__main__':
    assert __debug__
    main()

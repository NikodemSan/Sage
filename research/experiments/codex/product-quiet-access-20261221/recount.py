"""Cross-check A directly without importing the vectorized opportunity calculations."""
from collections import Counter
from pathlib import Path
import hashlib
import json
import numpy as np

HERE = Path(__file__).resolve().parent


def sha(f):
    with f.open('rb') as src:
        return hashlib.file_digest(src, 'sha256').hexdigest()


def read(name):
    return json.loads((HERE/name).read_bytes())


def main():
    roots, summary, out = (read(f+'.json') for f in ('roots','all','opportunity'))
    assert len(roots) == len(summary['logs']) == 360
    assert out['manifest'] == summary['manifest'] == sha(HERE/'inputs.json')
    assert out['collection'] == sha(HERE/'all.json')
    assert out['code'] == sha(HERE/'opportunity.py')
    checks = read('check.json')
    assert len(checks['logs']) == 6 and checks['logs'] == summary['logs'][:6]
    assert all(x['reversed_depths_identical'] for x in checks['logs'])
    assert len({t['game'] for t in roots}) == len(roots)
    counts, support = Counter(), Counter()
    for t, r in zip(roots, summary['logs'], strict=True):
        slot = t['slot']
        arm = 'A' if slot < 240 else 'B'
        assert t['group'] == r['group'] == arm and slot == r['slot']
        name = HERE/'rows'/f'{arm}{slot:03d}.npz'
        assert sha(name) == r['sha'] and r['nodes'] == 163840
        assert r['manifest'] == summary['manifest']
        if arm != 'A':
            continue
        c = Counter()
        with np.load(name, allow_pickle=False) as data:
            x = data['x']
        assert x.shape == (r['actions'],40) and x.dtype == np.int64
        i = 0
        while i < len(x):
            j = i+1
            while j < len(x) and x[i,39] == x[j,39]:
                j += 1
            g = x[i:j]
            i = j
            c['nonempty'] += 1
            if g[:,28].min() < 0 or g[:,30].min() < 0:
                c['capped'] += 1
                continue
            if not g[0,36] or len(g) < 2:
                continue
            c['eligible'] += 1
            c['legal_actions'] += len(g)
            alpha = int(g[0,7])
            same_pass = [k for k,(a,b) in enumerate(zip(g[:,27],g[:,29],strict=True)) if min(a,b)>alpha]
            failed = max(g[0,27],g[0,29]) <= alpha
            tried = set(np.flatnonzero(g[:,31] == 2))
            pruned = set(np.flatnonzero(g[:,31] == 1))
            parent_failed = g[0,35] <= alpha
            if parent_failed:
                assert len(tried)+len(pruned) == len(g)
            c['stable_exists'] += int(bool(same_pass))
            c['first_success'] += int(0 in same_pass)
            c['first_three'] += int(bool(same_pass) and same_pass[0] < 3)
            c['first_fails_later_pass'] += int(bool(same_pass) and failed)
            c['pruned_miss'] += int(parent_failed and bool(pruned.intersection(same_pass)))
            c['tried_miss'] += int(parent_failed and bool(tried.intersection(same_pass)))
            c['pruned_and_none_tried'] += int(parent_failed and bool(same_pass) and not tried)
        assert c['nonempty'] == r['nonempty']
        assert all(out['roots'][slot]['all'][k] == v for k,v in c.items())
        counts.update(c)
        support.update(k for k,v in c.items() if v)
    a = out['A']['all']
    assert all(counts[k]==a['counts'][k] for k in counts)
    assert support['pruned_miss'] == a['rates']['pruned_miss']['roots']
    n = counts['eligible']
    advance = (n >= 5000 and counts['capped']/counts['nonempty'] < .01
               and counts['first_fails_later_pass']/n >= .05
               and counts['pruned_miss']/n >= .005 and counts['pruned_miss'] >= 60
               and support['pruned_miss'] >= 30)
    assert advance == out['fit_one_predictor']
    print('All 360 archive hashes and both primary A rates verified.')
    print(json.dumps(dict(counts=counts, support=support['pruned_miss'], advance=advance),sort_keys=True))


if __name__ == '__main__':
    assert __debug__
    main()

"""Recount both matches by starting advantage. Run with Python 3.14, no engine."""
import json
import random
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
def read(path):
    return json.loads(path.read_bytes())

def interval(diffs):
    rng = random.Random(161226)
    n = len(diffs)
    s = sorted(sum(rng.choices(diffs, k=n)) / n for _ in range(20000))
    return [round(100 * x, 2) for x in [sum(diffs)/n, s[500], s[19499]]]

def wdl(scores):
    return [scores.count(x) for x in (1, 0.5, 0)]

def analyze(root, fast):
    plan = read(root/'evidence/plan.json')
    summ = read(root/'evidence/SUMMARY.json')
    cp = {r['fen']: r['cp'] for r in read(root/'opening-audit.json')['audit'] if r['selected']}
    assert all((50 <= abs(x) <= 135 if fast else abs(x) <= 35) for x in cp.values())
    blocks = defaultdict(dict)
    actual = defaultdict(list)
    for lane in summ['lanes']:
        games = read(root/'evidence'/('cpu%d' % lane['cpu'])/'verification.json')['games']
        for game in games:
            fen = game['fen']
            white = game['white'] == 'wide512'
            value = game['score']
            result = game['result']
            assert value == (0.5 if result == '1/2-1/2' else int(white == (result == '1-0')))
            assert white not in blocks[fen]
            blocks[fen][white] = value
            actual[game['opening']].append(value)
    assert actual == summ['wide512_opening_scores']
    assert len(blocks) == len(cp) == plan['openings_count']
    scores = [v[w] for v in blocks.values() for w in [True, False]]
    assert wdl(scores) == [summ['wide512_wdl'][key] for key in ('win','draw','loss')]
    w, d, l = wdl(scores)
    print(root.name, 'WDL', [w,d,l], 'decisive %', round(100*(w+l)/len(scores),2),
          '512 share of decisions %', round(100*w/(w+l),2))
    print('pair points', sorted(Counter(sum(v.values()) for v in blocks.values()).items()))
    print('two draws', sum(v[True] == v[False] == 0.5 for v in blocks.values()))
    if fast:
        # Both sides receive the favoured side once on the same start.
        a = [v[cp[f] > 0] for f,v in blocks.items()]
        b = [1-v[cp[f] < 0] for f,v in blocks.items()]
        print('favoured side WDL for 512',wdl(a),'and 256',wdl(b))
        print('defending side WDL for 512',wdl([1-x for x in b]),'and 256',wdl([1-x for x in a]))
        for label, target in [('extra wins starting ahead',1),('fewer losses starting ahead',0)]:
            diffs = [(int(x==target)-int(y==target))*(1 if target else -1) for x,y in zip(a,b)]
            print(label, sum(diffs), 'percentage points [mean, lo, hi]', interval(diffs))
        print('favoured score difference in points',sum(a)-sum(b))
    return plan, {' '.join(f.split()[:4]) for f in blocks}

if __name__ == '__main__':
    old, starts = analyze(HERE.parent/'match', True)
    new, fresh = analyze(HERE, False)
    assert old['weights'] == new['weights'] and old['files'] == new['files']
    assert starts.isdisjoint(fresh)
    print('Identical engine file manifests, no common start in first four FEN fields.')

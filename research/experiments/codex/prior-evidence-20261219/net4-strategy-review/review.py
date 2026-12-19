"""Review archived game data. Run python -B review.py PATH_TO_RYZEN."""
from pathlib import Path
from collections import defaultdict
import hashlib, json, sys, math
import numpy as np

root = Path(sys.argv[1])
sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
sets = ['net4-pawn-key-v9-120p05','net4-occupancy-v9-120p05','net4-occupancy-vs-pin-120p05']
out = {'inputs':{}, 'timing':{}}
pin, direct = defaultdict(list), defaultdict(list)
for name in sets:
    d = root/name/'evidence'
    s = json.loads((d/'SUMMARY.json').read_bytes())
    out['inputs'][name] = sha(d/'SUMMARY.json')
    assert len(s['lanes']) == 6
    games = 0
    first = lambda r:r['white'] if r['fen'].split()[1]=='w' else r['black']
    for lane in s['lanes']:
        p = d/('cpu'+str(lane['cpu']))/'match.jsonl'
        assert sha(p) == lane['hashes'][p.name]
        m = defaultdict(list)
        for row in map(json.loads, p.read_bytes().splitlines()):
            if row['event']=='move':
                assert not row['failure']
                m[row['engine']].append(row)
            if row['event']=='game':
                games += 1
                assert set(m) == {row['white'],row['black']}
                assert m[first(row)][0]['request']['fen'] == row['fen']
                if 'v9' not in m:
                    assert 'combined' in m
                    direct[row['fen']].append(row)
                elif 'pin' in m:
                    pin[row['fen']].append((row,m))
                m=defaultdict(list)
        assert not m
    assert games == s['games']
assert len(pin)==48 and len(direct)==36
assert all(len(x)==2 and {r['white'] for r,m in x}=={'pin','v9'} for x in pin.values())
assert all(len(x)==2 and {r['white'] for r in x}=={'pin','combined'} for x in direct.values())

def stats(x):
    b = np.random.default_rng(123).choice(x,(20000,len(x))).mean(1)
    return dict(n=len(x),mean=float(np.mean(x)),positive=int(sum(v>0 for v in x)),
                interval=np.quantile(b,[.025,.975]).tolist())

out['pin_score'] = stats([np.mean([r['sage_score'] for r,m in g]) for g in pin.values()])
sec = lambda rows,n: sum(x['elapsed_ms'] for x in rows[:n])/1000
out['identical_initial_v9_minus_pin_seconds'] = stats([
    sum((1 if first(r)=='v9' else -1)*sec(m[first(r)],1) for r,m in g) for g in pin.values()])
out['opening_moves_disagree'] = sum(len({m[first(r)][0]['response']['move'] for r,m in g})==2 for g in pin.values())
for n in [5,10,20,30,40]:
    for cutoff in sorted({n,40}):
        groups = [g for g in pin.values() if min(len(rows) for r,m in g for rows in m.values()) >= cutoff]
        dt = [np.mean([sec(m['v9'],n)-sec(m['pin'],n) for r,m in g]) for g in groups]
        result = stats(dt)
        result['means'] = {e:float(np.mean([sec(m[e],n) for g in groups for r,m in g])) for e in ['pin','v9']}
        out['timing'][f'{n}_min{cutoff}'] = result
x = [np.mean([r['sage_score'] for r in g]) for g in direct.values()]
sd = float(np.std(x,ddof=1))
assert abs(np.mean(x)-s['combined_score'])<1e-9
out['pilot'] = dict(pairs=len(x),sd=sd,approx_pairs_80pct_power_2sided_5pct={
    elo:math.ceil(((1.96+.842)*sd/(1/(1+10**(-elo/400))-.5))**2) for elo in (10,15,20,25,30)})
print(json.dumps(out,indent=2))

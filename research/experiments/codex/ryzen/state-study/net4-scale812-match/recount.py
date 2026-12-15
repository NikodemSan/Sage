"""Offline replay and independent paired recount. Run python -B recount.py."""
from collections import Counter, defaultdict
from contextlib import redirect_stdout
from pathlib import Path
from io import StringIO
import json, math, random
import chess.pgn
import runner
out=Path('evidence')
read=lambda p:json.loads(p.read_bytes())
plan=read(out/'plan.json')
summary=read(out/'SUMMARY.json')
assert read(out/'job-status.json')['status']=='verified'
assert runner.sha(out/'plan.json')=='b2ae4b30d9d07b2f5547bb0d1d18717d8c2ad7b986a01de55ae7a637649f1e90'
pairs=defaultdict(list)
bycolor=defaultdict(Counter)
starts=set()
decisive=[]
imports=calls=fallbacks=0
sparse=Counter()
for cpu in plan['lanes']:
    d=out/f'cpu{cpu}'
    buf=StringIO()
    with redirect_stdout(buf):runner.verify(Path('engines'),out,cpu)
    assert json.loads(buf.getvalue())==read(d/'verification.json')
    with (d/'match.pgn').open() as f:
        for i in range(16):
            g=chess.pgn.read_game(f)
            assert g and not g.errors
            c='White' if g.headers['White']=='scale812' else 'Black'
            assert g.headers[c]=='scale812'
            pt={'1-0':int(c=='White'),'0-1':int(c=='Black'),'1/2-1/2':0.5}[g.headers['Result']]
            name=g.headers['Opening']
            b=g.board()
            starts.add(b.fen())
            pairs[name].append((c,pt,b.fen()))
            bycolor[c][pt]+=1
            entered=False
            for m in g.mainline_moves():
                if len(b.piece_map()) in (7,8):entered=True
                b.push(m)
            sparse[entered,pt]+=1
            if pt!=0.5:decisive.append((int(g.headers['Round']),name,c,pt,entered))
        assert chess.pgn.read_game(f) is None
    for row in map(json.loads,(d/'match.jsonl').open()):
        if row['event']=='init':
            imports+=1
            assert row['accepted']
        elif row['event']=='move':
            calls+=1
            assert row['failure'] is None
            fallbacks+=int(row['response']['fallback'])
assert len(starts)==len(pairs)==48 and imports==192
for a,b in pairs.values():assert a[0]!=b[0] and a[2]==b[2]
units=[int(2*(a[1]+b[1])) for a,b in pairs.values()]
rng=random.Random(12122026)
dist=sorted(sum(rng.choices(units,k=48))/192 for _ in range(20000))
score=sum(units)/192
assert score==summary['scale812_fraction'] and [dist[500],dist[19499]]==summary['paired_95_score']
assert [units.count(i) for i in range(5)]==summary['pentanomial']
assert summary['cleared_screen']==(score>=.52 and dist[500]>.5)
print('results',score,dist[500],dist[19499],units.count(4),bycolor)
print('sparse',sparse,'checks',imports,calls,fallbacks)
print('decisive',sorted(decisive))
print('without sweep',(sum(units)-4)/188)

"""Independent check of the local Stage 2 completed match, from this folder."""
import json,hashlib,collections,math,statistics
from pathlib import Path
import chess,chess.pgn
D=Path('evidence')
read=lambda p: json.loads(p.read_bytes())
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
p=read(D/'plan.json')
s=read(D/'SUMMARY.json')
assert sha(D/'plan.json')==s['plan_sha256']==read(D/'launch-verification.json')['plan_sha256']
assert sorted(k for k,h in p['files']['control'].items() if p['files']['trial'][k]!=h)==['weights.npz', 'zboard.py', 'zengine.py', 'zeval.py', 'zsearch.py']
for path,files in [(Path('.'),p['harness']),(Path('assessment'),p['diagnostics'])]+[(Path('engines')/n,x) for n,x in p['files'].items()]:
    for k,h in files.items():assert sha(path/k)==h
audit={x['fen']:x for x in read(Path('opening-audit.json'))['audit'] if x['selected']}
groups=collections.defaultdict(list)
pairs=collections.defaultdict(dict)
rounds=set()
metrics=collections.defaultdict(collections.Counter)
ends=collections.Counter()
for cpu in p['lanes']:
    lane=D/f'cpu{cpu}'
    v=read(lane/'verification.json')
    assert len(v['games'])==len(p['schedule'][str(cpu)])==60
    for k,h in v['hashes'].items(): assert sha(lane/k)==h
    with (lane/'match.pgn').open() as f,(lane/'match.jsonl').open() as log:
        it=map(json.loads,log)
        assert next(it)['plan_sha256']==s['plan_sha256']
        for g,r in zip(p['schedule'][str(cpu)],v['games']):
            game=chess.pgn.read_game(f)
            assert not game.errors and game.headers['TimeControl']=='120+0.5'
            b=game.board()
            assert b.fen()==g['fen'] and g['round'] not in rounds and int(game.headers['Round'])==g['round']
            rounds.add(g['round'])
            clocks={'white': 120000.0, 'black': 120000.0}
            for c in clocks:
                row=next(it)
                assert game.headers[c.title()]==row['engine']==g[c] and row['accepted'] and row['ready']['network']==p['weights'][g[c]] and row['elapsed_ms']<=30000
            for m in game.mainline_moves():
                row=next(it)
                c='white' if b.turn else 'black'
                t=row['elapsed_ms']
                assert row['event']=='move' and row['engine']==g[c] and not row['failure']
                assert row['before_ms']==clocks[c] and 0<=t<=clocks[c] and row['request']==dict(fen=b.fen(),time_left_ms=int(clocks[c]))
                clocks[c]+=500-t
                assert math.isclose(row['after_ms'],clocks[c],abs_tol=1e-7)
                clocks[c]=row['after_ms']
                response=row['response']
                assert response['move']==m.uci() and b.is_legal(m)
                metrics[g[c]].update(calls=1,fallbacks=int(response['fallback']),ms=t,nodes=response.get('nodes') or 0)
                b.push(m)
            end=next(it)
            term=end['termination']
            ends[term]+=1
            assert term==game.headers['Termination']==r['termination']
            assert {'threefold_repetition':b.is_repetition(3),'checkmate':b.is_checkmate(),'insufficient_material':b.is_insufficient_material(),'fifty_moves':b.is_fifty_moves(),'stalemate':b.is_stalemate(),'local_ply_cap':b.ply()>=600}[term]
            outcome=b.result()
            if outcome=='*':outcome='1/2-1/2'
            assert outcome==game.headers['Result']==end['result']==r['result']
            white=g['white']=='trial'
            score=.5 if outcome=='1/2-1/2' else int(white==(outcome=='1-0'))
            assert r['score']==score
            fen=g['fen']
            assert white not in pairs[fen]
            pairs[fen][white]=score
            for key in ('all',f'cpu{cpu}','white' if white else 'black','favoured' if (audit[fen]['cp']>0)==white else 'disadvantaged'):
                groups[key].append(score)
        assert next(it,None) is None and chess.pgn.read_game(f) is None
assert rounds==set(range(1,361)) and len(pairs)==len(audit)==180 and all(len(x)==2 for x in pairs.values())
q=[sum(d.values())/2 for d in pairs.values()]
assert [q.count(i/4) for i in range(5)]==s['pentanomial'] and statistics.mean(q)==s['trial_fraction']
assert ends==s['terminations'] and s['usable_as_strength_screen']
print('all 360 games verified, 180 pairs',ends)
for k,x in groups.items(): print(k,[x.count(i) for i in (1,.5,0)],round(statistics.mean(x)*100,2))
print('paired normal 95% crosscheck', [round(100*(statistics.mean(q)+i*1.96*statistics.stdev(q)/math.sqrt(len(q))),2) for i in (-1,1)])
print(dict(metrics))
print("Arm name map",read(Path("spec.json"))["arms"])
import numpy as np
rng=np.random.default_rng(18122026)
penta=np.bincount([round(x*4) for x in q],minlength=5)
pct=rng.multinomial(len(q),penta/len(q),size=50000)@np.arange(5)*25/len(q)
ci=np.percentile(pct,[2.5,97.5])
print("Independent 50k pairs bootstrap percent",ci.tolist())
assert max(abs(ci-100*np.array(s["paired_95_score"])))<1.0
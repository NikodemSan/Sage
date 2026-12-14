"""Classify first primary detections and all playable supplementary detections."""
from window import *
p=read(ROOT/'plan.json')
a=read(ROOT/'verified.json')
co=read(ROOT/'cohort.json')
first={r['key']:r['preferred'] for r in co['rows'] if r['group']=='v9' and r['key']==co['first'].get(r['id'])}
extra={v['key']:v['better'] for arr in a['additional'].values() for v in arr if v['playable']}
assert not first.keys() & extra.keys()
rows=[]
for group,selected in [('primary',first),('secondary',extra)]:
    for key,better in selected.items():
        t=p['tasks'][key]
        b=chess.Board(t['fen'])
        def describe(m):
            mv=chess.Move.from_uci(m)
            assert mv in b.legal_moves
            return dict(san=b.san(mv),quiet=not (b.is_capture(mv) or mv.promotion),check=b.gives_check(mv))
        rows.append(dict(group=group,key=key,played=describe(t['played']),better=describe(better)))
print(len(rows),sum(r['better']['quiet'] and not r['better']['check'] for r in rows),sum(r['better']['quiet'] and not r['played']['quiet'] for r in rows))
write(ROOT/'classes.json',dict(script=sha(Path(__file__)),verified=sha(ROOT/'verified.json'),rows=rows))

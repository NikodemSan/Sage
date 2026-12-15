"""Read-only verification of the saved evidence, without weights, games or engines."""
import review,deeper,cross,mix,collections
from grade import *
for f in ['summary.json','deeper.json','cross-plan.json','mix-plan.json']:assert (ROOT/f).is_file()
assert sha(ROOT/'plan.json')=='a6da56db13c6607dc8509999204419cd45e9e8023d341dacc056efad398a0246'
assert sha(ROOT/'fixed-cases.json')==read('plan.json')['fixed_cases_sha256']
assert len(sys.argv)==1
review.run()
deeper.summarize()
cross.check()
mix.verify()
data,_=pairs()
cases=read('timed-cases.json')
assert len(cases)==len(set(c['game'] for c in cases))==144
assert len({tuple(c['fen'].split()[:4]) for c in cases})==144
assert collections.Counter((int(c['fen'].split()[-1]),c['fen'].split()[1]) for c in cases)=={(t,s):12 for t in [16,20,24,28,32,36] for s in 'wb'}
r=read('summary.json')['results'];diff={a['index'] for a in r if a['different']}
high={a['index'] for a in r if a['sign']}
assert len(diff)==35 and len(high)==7
p=read('deeper-plan.json')
assert sha(ROOT/'deeper.py')==p['harness']
for i in diff:
    v=read(f'raw/deep-{i}.json')
    assert set(v['scores'])=={a[k] for a in r if a['index']==i and a['different'] for k in ARMS}
    for u,row in v['scores'].items():
        assert set(row)==({'24','26'} if i in high else {'24'})
        for z in row.values():
            b=chess.Board(cases[i]['fen'])
            assert z['pv'][0]==u
            for m in z['pv']:b.push_uci(m)
for i in high:
    board=chess.Board(cases[i]['fen'])
    for prefix in ['cross','mix']:
        for row in read(f'raw/{prefix}-{i}.json')['rows']:
            for j in row['iterations']:
                assert chess.Move.from_uci(j['move']) in board.legal_moves
                if row.get('forced'):assert j['move']==row['forced']
for (i,rep),pair in data.items():
    for a,z in pair.items():
        assert z['iterations'][-1]['depth']==z['depth']
        if abs(z['wall_ms']-1500)>30:assert i in (117,127) and abs(z['score'])>29000
print('PASS. 24 fixed checks, 576 timed decisions, 35 deep grades, 7 crossed and mixed roots.')

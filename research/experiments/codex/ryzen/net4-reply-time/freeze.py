from runner import *
from collections import Counter
if __name__=='__main__':
    b=read(R/'build.json')
    assert sha(R/'build.py')==b['script']
    assert b['engines']['pin']==read(T/'plan.json')['engines']['pin']
    assert sha(SF)==read(H/'reference.json')['sf']=='c86215fa1977d53b82ed854540a4c7b025be4cd042276c85ba3de53fb9118911'
    controls={}
    for a in ARMS:
        x=read(R/f'check-{a}.json')
        assert x['arm']==a and len(x['rows'])==34 and x['build']==sha(R/'build.json')
        assert all(sha(R/'engines'/a/n)==h for n,h in b['engines'][a].items())
        for k,v in x['rows'].items():
            path=H/f'raw/live-{k}.json'
            assert sha(path)==v['prior']
            z=read(path)['results']
            u=z['base' if a=='pin' or z[a].get('inactive') else a]
            assert len(v['iterations'])==min(17,u['depth'])
            assert v['iterations']==[{n:j[n] for n in v['iterations'][0]} for j in u['calls'][:17]]
        controls[a]=x['rows']
    cases=read(R/'timed-cases.json')
    assert len(cases)==len({v['eco'] for v in cases})==len({v['game'] for v in cases})==144
    old=read(T/'timed-cases.json')
    assert not {v['game'] for v in old}&{v['game'] for v in cases}
    def canon(f):return ' '.join(f.split()[:4])
    seen={canon(f) for c in old for f in c['prefix'][12:]+[c['fen']]}
    hist=Counter()
    for c in cases:
        pos=chess.Board()
        for f,m in zip(c['prefix'],c['moves'],strict=True):
            assert f==pos.fen()
            pos.push_uci(m)
        assert pos.fen()==c['fen'] and pos.legal_moves.count()>=2 and not pos.is_game_over()
        s={canon(f) for f in c['prefix'][12:]+[c['fen']]}
        assert not seen&s
        seen.update(s);hist[(pos.fullmove_number,pos.turn)]+=1
    assert hist==Counter({(n,side):12 for n in range(16,37,4) for side in [True,False]})
    files=['sample.py','build.py','runner.py','analysis.py','freeze.py','timed-cases.json','inputs.json','build.json','near.patch','first.patch']+[f'check-{a}.json' for a in ARMS]
    O.mkdir()
    save(O/'plan.json',dict(arms=ARMS,source=b['source'],net=b['net'],engines=b['engines'],files={k:sha(R/k) for k in files},
        cpus=CPUS,lanes={str(cpu):[phase_order(i,z) for z in range(6)] for i,cpu in enumerate(CPUS)},sf=sha(SF),
        hard_ms=1500,soft_ms=15000,hash_mib=64,threads=1,depths=[20,22],
        design='144 fresh games, ECO unique. Seed 160014. Full prefix and D8 for previous three own turns. Rescue off. Six single-thread workers, one per physical Ryzen core. All permutations across lanes, reverse phase and within-lane order for second pass. No early stopping, no timing retries. 864 timed decisions. Keep partial moves. No paired game match.',
        primary='Forced Stockfish 18 AVX2 UCI_ShowWDL with cleared hash for every distinct move on any disagreement, mover view. Expected score (wins + draws/2)/1000. Primary mean paired difference D22 across all games averaging both passes, agreements zero, D20 sensitivity. Opening bootstrap 10000 draws seed 141260. Material +/-40 cp at both depths. Counts by pass. Close abs comparator <=100 cp D22, competitive <=200. D20 and D22 correlated.',
        gate='Advance only to review if near beats BOTH pin and first in mean D22 on each pass, positive mean D20 and positive D22 on unflagged, repeat-stable and competitive subsets. No excess material losses in close positions. Otherwise park or report timing inconclusive. No Elo claim. No automatic follow-up.',
        timing='Flag any decision CPU/wall <90%, >1530 ms or stopped below 1470 ms. Keep all primary. More than 14 affected games or median CPU share spread >2 percentage points invalidates advancement.'))
    print('Frozen',sha(O/'plan.json'),len(cases),'games',len(controls)*34,'verified controls')


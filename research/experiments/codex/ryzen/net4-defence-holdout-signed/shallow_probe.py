"""Test whether Net 4 can nominate better defensive probes at shallow depth."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import argparse
import os
import subprocess
import sys

from combined_cohort import ROOT, chess, read, sha, write, games
from replay_signed import instrument
from scout import CPUS, pin


def run_case(case, game, engine, evaluate):
    pos=chess.Board(game['fen'])
    hashes=[]
    played=case['logged']['response']['move']
    for row, move in zip(game['moves'][:len(case['prefix'])],case['prefix'],strict=True):
        assert row['request']['fen']==pos.fen() and row['response']['move']==move
        if row['engine']==case['arm'] and not row['response']['tablebase'] and row['request']['time_left_ms']>=100:
            hashes.append(pos.fen())
            pos.push_uci(move)
            hashes.append(pos.fen())
        else:
            pos.push_uci(move)
    assert pos.fen()==case['fen']
    hashes.append(pos.fen())
    pos.push_uci(played)
    root=pos.fen()
    legal=sorted(pos.legal_moves,key=lambda m:m.uci())
    cap=max(2,case['logged']['response']['nodes']//(100*len(legal)))
    engine.new_game()
    for fen in hashes:
        engine.set_position(fen)
    prefix=list(engine.game_hashes)
    grades=[]
    for move in legal:
        pos.push(move)
        engine.game_hashes=list(prefix)
        if pos.is_checkmate():
            static=10000
        elif pos.is_stalemate() or pos.is_insufficient_material():
            static=0
        else:
            engine.set_position(pos.fen())
            static=-int(evaluate(engine.bd,engine.st,engine.mode,engine.tbl_mg,engine.tbl_eg,engine.acc,
                                 0,engine.w1,engine.w2,engine.b2))
        pos.pop()
        engine.new_game()
        engine.sinfo[:]=0
        engine.game_hashes=list(prefix)
        chosen,value,depth=engine.search(root,60000,90000,max_depth=3,allow_rescue=False,node_cap=cap,forced=move.uci())
        info=engine.last_info
        available={d['depth']:d['score_cp'] for d in info['iterations']}
        assert info['stats']['nodes']<=cap
        if depth>=1:
            assert chosen==move.uci()
        grades.append(dict(move=move.uci(),san=pos.san(move),static=static,depths=available,nodes=info['stats']['nodes']))
    targets=[case['grades'][str(d)]['played']['pv'][1:2] for d in (20,22)]
    reply=targets[0][0] if targets[0] and targets[0]==targets[1] else None
    target=next((a for a in grades if a['move']==reply),None)
    ranks={}
    for name, depth in (('static',None),('depth1',1),('depth2',2),('depth3',3)):
        if not target:
            break
        scores=[a['static'] if depth is None else a['depths'].get(depth) for a in grades]
        threshold=target['static'] if depth is None else target['depths'].get(depth)
        ranks[name]=None if threshold is None else dict(best=1+sum(v is not None and v>threshold for v in scores),
                worst=sum(v is None or v>=threshold for v in scores),complete=sum(v is not None for v in scores), score=threshold)
    return dict(reply=reply,cap_per_move=cap,cap_root=case['logged']['response']['nodes'],grades=grades,ranks=ranks)


def worker(lane):
    plan=read(ROOT/'shallow-plan.json')
    data=read(ROOT/'cases.json')['cases']
    assert plan['harness']==sha(Path(__file__)) and plan['cases']==sha(ROOT/'cases.json')
    pin(CPUS[lane])
    package=ROOT/'engines'/'pin'
    assert all(sha(package/k)==v for k,v in plan['package'].items())
    for key in tuple(os.environ):
        if key.upper().startswith('SAGE_'):
            del os.environ[key]
    os.environ['NUMBA_CACHE_DIR']=str(package/f'numba-cache-{lane}')
    helpers=(instrument.AUDIT, ROOT.parent/'net4-v9-search-loss-audit')
    sys.path[:]=[str(package),*(entry for entry in sys.path if Path(entry).resolve() not in helpers)]
    import agent
    from zeval import evaluate
    archive=games()
    for i in plan['schedule'][lane]:
        case=data[i]
        out=run_case(case,archive[case['archive']][case['round']],agent.ENGINE,evaluate)
        print(i,case['opening'],out['reply'],out['ranks'],sum(x['nodes'] for x in out['grades']),flush=True)
        write(ROOT/'raw'/f'shallow-{i}.json',dict(case=i,plan=sha(ROOT/'shallow-plan.json'),result=out))


def run():
    initial=read(ROOT/'cases.json'); replay=read(ROOT/'replay-plan.json')
    indices=[i for i,c in enumerate(initial['cases']) if not c['control'] or c['archive']=='selfplay']
    schedule=[[] for _ in CPUS]
    for i,index in enumerate(indices):
        schedule[i%len(CPUS)].append(index)
    p=ROOT/'shallow-plan.json'
    write(p,dict(harness=sha(Path(__file__)),cases=sha(ROOT/'cases.json'),package=replay['packages']['pin']['diagnostics'],
                 schedule=schedule, budget='Each legal reply has the same share of 1% of the archived root node budget.',
                 signal='Rank the agreed expert reply by raw Net 4 evaluation and by isolated D1-D3 search. ' 
                        'Check it ranks unambiguously in top three in at least two of three demonstrated positives, including the holdout.'))
    def launch(lane):
        with (ROOT/'raw'/f'shallow-lane-{lane}.log').open('xb') as log:
            subprocess.run([sys.executable,'-B',__file__,'worker',str(lane)],cwd=ROOT,stdout=log,stderr=log,
                           check=True,creationflags=subprocess.CREATE_NO_WINDOW)
    with ThreadPoolExecutor(max_workers=len(CPUS)) as pool:
        list(pool.map(launch,range(len(CPUS))))
    outputs=[read(ROOT/'raw'/f'shallow-{i}.json') for i in indices]
    assert all(r['plan']==sha(p) for r in outputs)
    write(ROOT/'shallow.json',dict(plan=sha(p),results=outputs))


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('mode',choices=['run','worker'])
    p.add_argument('lane',type=int,nargs='?')
    args=p.parse_args()
    if args.mode=='run':
        run()
    else:
        worker(args.lane)

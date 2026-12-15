"""Trace natural reply ordering and compare rank promotion with reduction relief."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import argparse
import os
import subprocess
import sys

from combined_cohort import PREVIOUS, ROOT, SOURCES, games
from scout import CPUS, STOCKFISH, chess, oracle_search, pin, read, sha, write
import replay_replies as instrument
from summarize import compare

EXTRA = ('SCORE_RANK','LEGAL_RANK','SCORE','HISTORY','SEE','REDUCTION','TRACE_DEPTH',
         'PICK_DEPTH','FULL_DEPTH','HASH_MOVE','STAND','CUT','PV','POLICY_COUNT')


def replace(source,old,new):
    assert source.count(old)==1, old
    return source.replace(old,new)


def prepare(build):
    instrument.ROOT=ROOT
    instrument.ARCHIVES=SOURCES
    instrument.WATCH=tuple(instrument.WATCH)+EXTRA if 'SCORE_RANK' not in instrument.WATCH else instrument.WATCH
    archive = {'combined':'selfplay','pin':'selfplay','faster':'fresh','pawn-key':'earlier'}[build]
    manifest=instrument.prepare(build,archive)
    p=ROOT/'engines'/build/'zsearch.py'
    text=p.read_text(encoding='utf-8')
    assert text.count('np.uint64(sinfo[SI_W_KEY])') == 2
    text=text.replace('np.uint64(sinfo[SI_W_KEY])','sinfo[SI_W_KEY]')
    start=text.index('        if sinfo[SI_W_PROMOTE]:')
    end=text.index('\n    best = -INF',start)
    text=text[:start]+'''        for wi in range(n):
            if mv[wi] != sinfo[SI_W_MOVE]:
                continue
            if depth >= sinfo[SI_W_TRACE_DEPTH]:
                rank = 1
                score_before = sc[wi]
                for wj in range(n):
                    if sc[wj] > score_before or (sc[wj] == score_before and wj < wi):
                        rank += 1
                sinfo[SI_W_SCORE_RANK] = rank
                sinfo[SI_W_SCORE] = score_before
                sinfo[SI_W_TRACE_DEPTH] = depth
                sinfo[SI_W_HASH_MOVE] = int(mv[wi] == tt_move)
                sinfo[SI_W_STAND] = static_eval
                sinfo[SI_W_CUT] = int(cut_node)
                sinfo[SI_W_PV] = int(pv_node)
                sinfo[SI_W_SEE] = int(see_ge(bd, mv[wi], 0, sbuf))
            if sinfo[SI_W_PROMOTE] == 1:
                sc[wi] = SC_TT + 1
            break
'''+text[end:]
    text=replace(text,'        # PVS with LMR. Stage 0:', '''        if watch_move and depth >= sinfo[SI_W_PICK_DEPTH]:
            sinfo[SI_W_LEGAL_RANK] = legal
            sinfo[SI_W_PICK_DEPTH] = depth
            sinfo[SI_W_HISTORY] = hscore
            sinfo[SI_W_REDUCTION] = red
        if watch_move and sinfo[SI_W_PROMOTE] == 2:
            red = 0
        if ply == 1 and pv_node and is_quiet and not incheck and red > 2 and sinfo[SI_W_PROMOTE] == 3:
            red = 2
            sinfo[SI_W_POLICY_COUNT] += 1
        # PVS with LMR. Stage 0:''')
    text=replace(text,'                    sinfo[SI_W_FULL] += 1',
                 '                    sinfo[SI_W_FULL] += 1\n                    sinfo[SI_W_FULL_DEPTH] = max(sinfo[SI_W_FULL_DEPTH], c_depth)')
    p.write_text(text,encoding='utf-8',newline='\n')
    manifest['diagnostics']['zsearch.py']=sha(p)
    return manifest


def planner():
    cohort=read(ROOT/'cases.json')
    assert cohort['plan']==sha(ROOT/'combined-plan.json')
    initial=read(PREVIOUS/'full-plan.json')
    source=PREVIOUS/'full_history.py'
    assert sha(source)==initial['harness']
    code = source.read_text(encoding='utf-8-sig')
    # Reuse the exact full-history reconstruction, with a reduction-only comparison
    # from the same snapshot. Keep the previously frozen test intact.
    code = code[:code.index('\ndef worker(')]
    code = replace(code,'from scout import chess, games, oracle_search, pin, read, sha, write',
                   'from scout import chess')
    first=code.index("    restore(state)\n    variants['extra']")
    last=code.index('    return dict(id=index',first)
    code=code[:first]+'''        restore(state)
        variants['reduction_only'] = search(board,cap+1,depth,watch=(*watch[:2],2))
    restore(state)
    variants['pv_reply_cap'] = search(board,cap+1,depth,watch=(*watch[:2],3))
'''+code[last:]
    worker=ROOT/'frozen_history.py'
    with worker.open('x',encoding='utf-8',newline='\n') as out:
        out.write(code)
    archives=games()
    weights=[]
    for i,c in enumerate(cohort['cases']):
        prior=sum((r['response']['nodes'] or 0) for r in archives[c['archive']][c['round']]['moves'][:len(c['prefix'])]
                  if r['engine']==c['arm'])
        weights.append((prior+3*c['logged']['response']['nodes'],i))
    schedule=[[] for _ in CPUS]; work=[0 for _ in CPUS]
    for nodes,index in sorted(weights,reverse=True):
        slot=min(range(len(CPUS)),key=work.__getitem__)
        work[slot]+=nodes
        schedule[slot].append(index)
    packages={b:prepare(b) for b in sorted({c['arm'] for c in cohort['cases']})}
    write(ROOT/'replay-plan.json',dict(cases=sha(ROOT/'cases.json'),harness=sha(Path(__file__)),
          original_replay_harness=sha(Path(instrument.__file__)),full_history=sha(source),frozen_history=sha(worker),
          packages=packages,schedule=schedule,estimated_nodes=work,cpus=CPUS,oracle=sha(STOCKFISH),
          watch_order=instrument.WATCH,state=initial['state'],comparison='One reply agreed by Stockfish D20 and D22. Search ordinary, reply sorted first, and watched reply with its ordinary order and zero reduction. The oracle-free arm caps quiet LMR at two plies at the first opposing PV node outside check. Use logged work/depth caps.'))


def worker(lane,build):
    plan=read(ROOT/'replay-plan.json')
    assert plan['harness']==sha(Path(__file__)) and plan['cases']==sha(ROOT/'cases.json')
    assert plan['oracle']==sha(STOCKFISH) and plan['frozen_history']==sha(ROOT/'frozen_history.py')
    import frozen_history as replay
    replay.WATCH=tuple(plan['watch_order'])
    pin(CPUS[lane])
    cases=read(ROOT/'cases.json')['cases']
    archive=games()
    package=ROOT/'engines'/build
    assert all(sha(package/k)==v for k,v in plan['packages'][build]['diagnostics'].items())
    for key in tuple(os.environ):
        if key.upper().startswith('SAGE_'):
            del os.environ[key]
    os.environ['NUMBA_CACHE_DIR']=str(package/f'numba-cache-{lane}')
    helpers=(instrument.AUDIT, ROOT.parent/'net4-v9-search-loss-audit')
    sys.path[:]=[str(package),*(entry for entry in sys.path if Path(entry).resolve() not in helpers)]
    with chess.engine.SimpleEngine.popen_uci(str(STOCKFISH),cwd=STOCKFISH.parent,timeout=120) as sf:
        sf.configure({'Threads':1,'Hash':64})
        for index in plan['schedule'][lane]:
            case=cases[index]
            if case['arm']!=build:
                continue
            game=archive[case['archive']][case['round']]
            row=replay.run_case(index,case,game,plan)
            board=chess.Board(game['fen'])
            for move in case['prefix']:
                board.push_uci(move)
            moves={row['ordinary']['move'],*(v['move'] for v in row['analyses'].values())}
            row['grade']={}
            for depth in (20,22):
                existing={g['move']:g for g in case['grades'][str(depth)].values()}
                row['grade'][str(depth)]={m:(existing.get(m) or oracle_search(sf,board,chess.engine.Limit(depth=depth),
                                                chess.Move.from_uci(m))) for m in sorted(moves)}
            row['paired']={name:compare(row,row['ordinary'],arm,[20,22]) for name,arm in row['analyses'].items()}
            write(ROOT/'raw'/f'case-{index}.json',dict(plan=sha(ROOT/'replay-plan.json'),lane=lane,row=row))
            print(index,case['round'],case['opening'],case['control'],row['archive_exact'],row['reply'],row['paired'],flush=True)


def run():
    plan=read(ROOT/'replay-plan.json')
    cases=read(ROOT/'cases.json')['cases']
    def launch(lane):
        for build in sorted({cases[i]['arm'] for i in plan['schedule'][lane]}):
            with (ROOT/'raw'/f'replay-{lane}-{build}.log').open('xb') as log:
                subprocess.run([sys.executable,'-B',__file__,'worker',str(lane),build],cwd=ROOT,stdout=log,
                               stderr=log,check=True,creationflags=subprocess.CREATE_NO_WINDOW)
    with ThreadPoolExecutor(max_workers=len(CPUS)) as pool:
        list(pool.map(launch,range(len(CPUS))))
    evidence=[read(ROOT/'raw'/f'case-{i}.json') for i in range(len(cases))]
    assert all(r['plan']==sha(ROOT/'replay-plan.json') for r in evidence)
    write(ROOT/'replays.json',dict(plan=sha(ROOT/'replay-plan.json'),results=evidence))


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('mode',choices=['freeze','run','worker'])
    p.add_argument('lane',type=int,nargs='?')
    p.add_argument('build',nargs='?')
    args=p.parse_args()
    if args.mode=='freeze':
        planner()
    elif args.mode=='run':
        run()
    else:
        worker(args.lane,args.build)

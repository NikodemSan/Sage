"""Replay all available preceding searches and compare two isolated root moves."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import os
import subprocess
import sys

from replay_replies import AUDIT, ARCHIVES, CPUS, ROOT, STOCKFISH, WATCH
from scout import chess, games, oracle_search, pin, read, sha, write


def run_case(index, case, game, plan):
    import agent
    import zboard as zb
    import zsearch as zs

    engine = agent.ENGINE
    engine.new_game()
    engine.sinfo[:] = 0
    board = chess.Board(game['fen'])

    def encode(pos, move):
        bd, st, buf = engine.bd.copy(), engine.st.copy(), engine.mvbuf[0].copy()
        zb.set_fen(bd, st, pos.fen())
        count = zb.gen_moves(bd, st, buf, False)
        encoded, = (int(m) for m in buf[:count] if zb.move_to_uci(m) == move)
        key = int(zb.compute_hash(bd, st))
        return (key if key < 2**63 else key - 2**64), encoded

    def search(pos, nodes, depth, forced='', watch=(0, 0, 0)):
        move, score, complete = engine.search(pos.fen(), 60000, 90000, max_depth=depth, allow_rescue=False,
                                              node_cap=nodes, forced=forced, watch=watch)
        info = engine.last_info
        assert info['stats']['nodes'] <= nodes
        return dict(move=move, score=score, depth=complete, info=info,
                    watch={k.lower(): int(engine.sinfo[getattr(zs,'SI_W_'+k)]) for k in WATCH[3:]},
                    pv=zs.find_pv(engine.bd,engine.st,engine.undo,engine.hs,engine.tt,max_len=14))

    def snapshot():
        return (list(engine.game_hashes), *(getattr(engine, k).copy() for k in plan['state']))

    def restore(state):
        hashes, *arrays = state
        engine.game_hashes = list(hashes)
        for key, array in zip(plan['state'], arrays, strict=True):
            getattr(engine, key)[:] = array

    def matched(pos, logged, watch=(0, 0, 0)):
        cap, depth = logged['nodes'], logged['depth']
        origin = snapshot()
        normal = search(pos, cap+1, depth, watch=watch)
        used_depth = depth
        exact = lambda r: (r['move'],r['score'],r['info']['stats']['nodes']) == (logged['move'],logged['score_cp'],cap)
        if not exact(normal) and normal['info']['stats']['nodes'] < cap:
            restored_normal = snapshot()
            restore(origin)
            deeper = search(pos, cap, depth+1, watch=watch)
            if exact(deeper):
                normal, used_depth = deeper, depth+1
            else:
                restore(restored_normal)
                engine.set_position(pos.fen())
        return normal, used_depth, exact(normal)

    prime = []
    for row, move in zip(game['moves'][:len(case['prefix'])], case['prefix'], strict=True):
        assert row['request']['fen'] == board.fen() and row['response']['move'] == move
        logged = row['response']
        if row['engine'] == case['arm'] and not logged['tablebase'] and row['request']['time_left_ms'] >= 100:
            if logged['depth'] and logged['nodes']:
                replay, _, exact = matched(board, logged)
                prime.append({'ply':row['ply'], 'exact':exact, 'logged':logged,
                              'replay':dict(move=replay['move'], score=replay['score'], depth=replay['depth'],
                                            nodes=replay['info']['stats']['nodes'])})
            else:
                engine.set_position(board.fen())
            engine.push_own_move(encode(board, move)[1])
        board.push_uci(move)
    assert board.fen() == case['fen']
    state = snapshot()
    logged = case['logged']['response']
    cap = logged['nodes']
    preferred = case['grades']['22']['best']['move']
    played = logged['move']
    child = board.copy()
    child.push_uci(played)
    replies = [case['grades'][str(d)]['played']['pv'][1:2] for d in (20,22)]
    reply = replies[0][0] if replies[0] and replies[0]==replies[1] else None
    watch = (*encode(child,reply),0) if reply else (0,0,0)
    baseline, depth, exact = matched(board, logged, watch)
    variants = {}
    if reply:
        restore(state)
        variants['priority'] = search(board,cap+1,depth,watch=(*watch[:2],1))
    restore(state)
    variants['extra'] = search(board,int(cap*1.60),logged['depth']+1,watch=watch)
    for name, forced in (('played_only',played), ('preferred_only',preferred)):
        restore(state)
        hook = (*watch[:2],1) if forced == played and reply else (0,0,0)
        variants[name] = search(board,cap+1,depth,forced=forced,watch=hook)
        assert variants[name]['move'] == forced
    return dict(id=index,case=case,reply=reply,prime=prime,ordinary=baseline,archive_exact=exact,analyses=variants)


def worker(index, lane):
    plan = read(ROOT/'full-plan.json')
    assert plan['harness']==sha(Path(__file__)) and plan['initial_plan']==sha(ROOT/'replay-plan.json')
    initial = read(ROOT/'replay-plan.json')
    case = read(ROOT/'cases.json')['cases'][index]
    game = games(case['archive'])[case['round']]
    package = ROOT/'engines'/case['arm']
    assert all(sha(package/k)==v for k,v in initial['packages'][case['arm']]['diagnostics'].items())
    pin(CPUS[lane])
    for key in tuple(os.environ):
        if key.upper().startswith('SAGE_'):
            del os.environ[key]
    os.environ['NUMBA_CACHE_DIR'] = str(package/f'numba-cache-{lane}')
    helpers = (AUDIT, ROOT.parent/'net4-v9-search-loss-audit')
    sys.path[:] = [str(package), *(p for p in sys.path if Path(p).resolve() not in helpers)]
    row = run_case(index,case,game,plan)
    board = chess.Board(game['fen'])
    for move in case['prefix']:
        board.push_uci(move)
    moves = {row['ordinary']['move'], *(arm['move'] for arm in row['analyses'].values())}
    with chess.engine.SimpleEngine.popen_uci(str(STOCKFISH),cwd=STOCKFISH.parent,timeout=120) as sf:
        sf.configure({'Threads':1,'Hash':64})
        row['grade'] = {}
        for depth in (20,22):
            existing = {g['move']:g for g in case['grades'][str(depth)].values()}
            row['grade'][depth] = {m:(existing.get(m) or oracle_search(sf,board,chess.engine.Limit(depth=depth),
                                                    chess.Move.from_uci(m))) for m in sorted(moves)}
    write(ROOT/'raw'/f'full-{index}.json',dict(plan=sha(ROOT/'full-plan.json'),row=row))
    print(index, [sum(r['exact'] for r in row['prime']),len(row['prime'])], row['archive_exact'],
          row['ordinary']['move'], {k:(v['move'],v['score'],v['depth']) for k,v in row['analyses'].items()},flush=True)


def run():
    initial = read(ROOT/'replays.json')
    losses = [r['row']['id'] for r in initial['results'] if not r['row']['case']['control']]
    schedule = [[0,5],[1,4],[2],[3],[6]]
    assert sorted(index for group in schedule for index in group)==losses
    assert sha(STOCKFISH)==read(ROOT/'replay-plan.json')['oracle']
    plan_path = ROOT/'full-plan.json'
    assert not plan_path.exists()
    write(plan_path,dict(harness=sha(Path(__file__)),initial_plan=sha(ROOT/'replay-plan.json'), schedule=schedule,
                         selection='All previously frozen loss cases', cpus=CPUS[:len(schedule)],
                         state=['tt','history','cont','caphist','counter','corr','sinfo'],
                         budget='Every prior searchable own turn at its archived cap; compare both isolated candidates at the same depth and node limits.'))
    def launch(lane):
        for index in schedule[lane]:
            with (ROOT/'raw'/f'full-{index}.log').open('xb') as log:
                subprocess.run([sys.executable,'-B',__file__,'worker',str(index),str(lane)],cwd=ROOT,stdout=log,
                               stderr=log,check=True,creationflags=subprocess.CREATE_NO_WINDOW)
    with ThreadPoolExecutor(max_workers=len(schedule)) as pool:
        list(pool.map(launch,range(len(schedule))))
    rows = [read(ROOT/'raw'/f'full-{i}.json') for i in losses]
    assert all(r['plan']==sha(plan_path) for r in rows)
    write(ROOT/'full-replays.json',dict(plan=sha(plan_path),results=rows))


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('mode',choices=['run','worker'])
    p.add_argument('index',type=int,nargs='?')
    p.add_argument('lane',type=int,nargs='?')
    args=p.parse_args()
    if args.mode=='worker':
        worker(args.index,args.lane)
    else:
        run()

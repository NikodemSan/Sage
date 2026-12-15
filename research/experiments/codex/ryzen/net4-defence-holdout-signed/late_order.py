"""Test charging one late use of the Net 4 reply-order signal."""
from argparse import ArgumentParser
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from textwrap import dedent
import inspect
import os
import subprocess
import sys

from shallow_order import CASES, REPLAY, ROOT, PLAN as ORDER_PLAN, instrument
from combined_cohort import games
from replay_signed import replace
from scout import STOCKFISH, chess, oracle_search, pin, read, sha, write
from summarize import compare

ORDER_RESULTS = ROOT / 'shallow-orders.json'
PLAN = ROOT / 'late-order-plan.json'
HARNESS = ROOT / 'frozen_late_order.py'
SOURCE = ROOT / 'frozen_shallow_order.py'
INDICES = (0, 15, 16, 19, 20, 24)


def freeze():
    order_plan = read(ORDER_PLAN)
    assert order_plan['harness'] == sha(SOURCE)
    order = read(ORDER_RESULTS)
    assert order['plan'] == sha(ORDER_PLAN)
    code = replace(SOURCE.read_text(encoding='utf-8-sig'),
                   "def search(pos, nodes, depth, forced='', watch=(0, 0, 0)):",
                   "def search(pos, nodes, depth, forced='', watch=(0, 0, 0), late_gate=0):")
    code = replace(code, 'node_cap=nodes, forced=forced, watch=watch)',
                   'node_cap=nodes, forced=forced, watch=watch, late_gate=late_gate)')
    code = replace(code, "watch=nominated)}", "watch=nominated, late_gate=encode(board, played)[1])}")
    with HARNESS.open('x', encoding='utf-8', newline='\n') as out:
        out.write(code)
    write(PLAN, dict(runner=sha(Path(__file__)), order_plan=sha(ORDER_PLAN), order_results=sha(ORDER_RESULTS),
                     cases=sha(CASES), harness=sha(HARNESS), replay=sha(REPLAY), indices=INDICES,
                     cpus=order_plan['cpus'], inputs={str(i):order_plan['inputs'][str(i)] for i in INDICES},
                     treatment='After at least one quarter of available nodes have been searched and '
                               'the preceding completed best move leads to the probed child, promote '
                               'the D1-nominated reply for one root iteration including aspiration retries.',
                     gate='Keep at least two substantial recoveries including Scotch, with no lower '
                          'depth or substantial move-quality regression in the three selected controls.',
                     selection='Retest all three broad-order recoveries, the two controls that lost '
                               'the most iterations, and the Scotch control from the recovered game.'))


def patch_engine():
    import zengine

    source = dedent(inspect.getsource(zengine.Engine.search))
    source = replace(source, 'watch=(0, 0, 0))', 'watch=(0, 0, 0), late_gate=0)')
    source = replace(source, '    while depth <= max_depth and not self.abort:',
                     '''    fired_at = 0
    while depth <= max_depth and not self.abort:
        if late_gate:
            self.sinfo[zs.SI_W_PROMOTE] = 0
            if (not fired_at and last_depth > 0 and best_move == late_gate
                    and int(self.sinfo[zs.SI_NODES]) * 4 >= node_cap):
                self.sinfo[zs.SI_W_PROMOTE] = watch[2]
                fired_at = depth''')
    source = replace(source, '    self.last_info = normal_info',
                     "    if late_gate:\n        normal_info['probe_iteration'] = fired_at\n    self.last_info = normal_info")
    scope = {}
    exec(compile(source, str(Path(__file__).with_name('late_search_hook')), 'exec'), vars(zengine), scope)
    zengine.Engine.search = scope['search']


def worker(lane):
    plan = read(PLAN)
    for key, path in (('runner',Path(__file__)),('order_plan',ORDER_PLAN),('order_results',ORDER_RESULTS),
                      ('cases',CASES),('harness',HARNESS),('replay',REPLAY)):
        assert plan[key] == sha(path)
    index = plan['indices'][lane]
    previous = read(REPLAY)
    assert previous['oracle'] == sha(STOCKFISH)
    import frozen_late_order as replay
    replay.WATCH = tuple(previous['watch_order'])
    case = read(CASES)['cases'][index]
    old = next(r['row'] for r in read(ORDER_RESULTS)['results'] if r['row']['id'] == index)
    game = games()[case['archive']][case['round']]
    pin(plan['cpus'][lane])
    build = case['arm']
    package = ROOT / 'engines' / build
    assert all(sha(package / name) == checksum for name, checksum in previous['packages'][build]['diagnostics'].items())
    for key in tuple(os.environ):
        if key.upper().startswith('SAGE_'):
            del os.environ[key]
    # The broad replay assigned Numba cache slots by build and worker index.
    old_lanes = read(ORDER_PLAN)['schedule']
    cache_lane, = (i for i, cases in enumerate(old_lanes) if index in cases)
    os.environ['NUMBA_CACHE_DIR'] = str(package / f'numba-cache-{cache_lane}')
    helpers = (instrument.AUDIT, ROOT.parent / 'net4-v9-search-loss-audit')
    sys.path[:] = [str(package), *(entry for entry in sys.path if Path(entry).resolve() not in helpers)]
    patch_engine()
    selection = plan['inputs'][str(index)]
    row = replay.run_case(index, {**case, **selection}, game, previous)
    assert row['archive_exact'] and row['prime'] == old['prime']
    baseline = row['ordinary']
    variant = row['analyses']['shallow_order']
    assert variant['info']['stats']['nodes'] + selection['probe_nodes'] <= case['logged']['response']['nodes'] + 1
    board = chess.Board(game['fen'])
    for move in case['prefix']:
        board.push_uci(move)
    row['grade'] = {}
    with chess.engine.SimpleEngine.popen_uci(str(STOCKFISH), cwd=STOCKFISH.parent, timeout=120) as sf:
        sf.configure({'Threads':1, 'Hash':64})
        for depth in ('20', '22'):
            row['grade'][depth] = {
                move: old['grade'][depth].get(move) or oracle_search(
                    sf, board, chess.engine.Limit(depth=int(depth)), chess.Move.from_uci(move))
                for move in sorted({baseline['move'],variant['move']})
            }
    row['paired'] = compare(row, baseline, variant, [20, 22])
    write(ROOT / 'raw' / f'late-order-{index}.json', dict(plan=sha(PLAN), lane=lane, row=row))
    print(index, case['opening'], 'at', variant['info']['probe_iteration'], baseline['depth'], variant['depth'],
          board.san(chess.Move.from_uci(variant['move'])), row['paired'], flush=True)


def run():
    plan = read(PLAN)
    def launch(lane):
        with (ROOT / 'raw' / f'late-order-lane-{lane}.log').open('xb') as log:
            subprocess.run([sys.executable,'-B',__file__,'worker',str(lane)],cwd=ROOT,stdout=log,
                           stderr=log,check=True,creationflags=subprocess.CREATE_NO_WINDOW)
    with ThreadPoolExecutor(max_workers=len(plan['cpus'])) as pool:
        list(pool.map(launch, range(len(plan['indices']))))
    results = [read(ROOT / 'raw' / f'late-order-{index}.json') for index in plan['indices']]
    assert all(r['plan'] == sha(PLAN) for r in results)
    improvements = [r['row'] for r in results if not r['row']['case']['control'] and r['row']['paired']['result']=='improved']
    controls = [r['row'] for r in results if r['row']['case']['control']]
    passed = len(improvements)>=2 and any(r['id']==15 for r in improvements) and all(
        r['paired']['result']!='regressed' and r['analyses']['shallow_order']['depth']>=r['ordinary']['depth']
        for r in controls)
    write(ROOT / 'late-orders.json', dict(plan=sha(PLAN), results=results, passed=passed))


if __name__ == '__main__':
    parser = ArgumentParser()
    parser.add_argument('mode', choices=('freeze','run','worker'))
    parser.add_argument('lane', type=int, nargs='?')
    args = parser.parse_args()
    if args.mode == 'freeze':
        freeze()
    elif args.mode == 'run':
        run()
    else:
        worker(args.lane)
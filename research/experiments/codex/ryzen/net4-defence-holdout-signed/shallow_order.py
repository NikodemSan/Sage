"""Replay the highest graded Net 4 reply, charging the probe to the node budget."""
from argparse import ArgumentParser
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import os
import subprocess
import sys

from combined_cohort import ROOT, games
from replay_signed import instrument
from scout import CPUS, STOCKFISH, chess, oracle_search, pin, read, sha, write
from summarize import compare

PLAN = ROOT / 'shallow-order-plan.json'
CASES = ROOT / 'cases.json'
PROBE = ROOT / 'shallow.json'
REPLAY = ROOT / 'replay-plan.json'
PREVIOUS_RUN = ROOT / 'replays.json'
SOURCE = ROOT / 'frozen_history.py'
HARNESS = ROOT / 'frozen_shallow_order.py'


def freeze():
    shallow = read(PROBE)
    assert shallow['plan'] == sha(ROOT / 'shallow-plan.json')
    assert read(PREVIOUS_RUN)['plan'] == sha(REPLAY)
    previous = read(REPLAY)
    assert previous['cases'] == sha(CASES) and previous['frozen_history'] == sha(SOURCE)
    cases = read(CASES)['cases']
    code = SOURCE.read_text(encoding='utf-8-sig')
    start = code.index('    variants = {}')
    end = code.index('    return dict(id=index', start)
    code = code[:start] + '''    restore(state)
    nominated = (*encode(child, case['probe_reply']), 1)
    variants = {'shallow_order': search(board, cap+1-case['probe_nodes'], depth, watch=nominated)}
''' + code[end:]
    # Carry the archived node limit while charging the separately executed probe.
    with HARNESS.open('x', encoding='utf-8', newline='\n') as out:
        out.write(code)
    archive = games()
    inputs = {}
    for row in shallow['results']:
        index = row['case']
        assert row['plan'] == shallow['plan']
        grades = row['result']['grades']
        assert all('1' in grade['depths'] for grade in grades)
        nominated = min(grades, key=lambda grade: (-grade['depths']['1'], grade['move']))
        cost = sum(grade['nodes'] for grade in grades)
        cap = cases[index]['logged']['response']['nodes']
        assert 0 < cost <= cap // 100
        inputs[index] = {'probe_reply': nominated['move'], 'probe_nodes': cost,
                         'reply_count': len(grades), 'd1_cp': nominated['depths']['1'],
                         'ties': sum(grade['depths']['1'] == nominated['depths']['1'] for grade in grades)}
    schedule = [[] for _ in CPUS]
    weights = [0 for _ in CPUS]

    def work(index):
        case = cases[index]
        game = archive[case['archive']][case['round']]
        prior = sum((r['response']['nodes'] or 0) for r in game['moves'][:len(case['prefix'])]
                    if r['engine'] == case['arm'])
        return prior + 2 * case['logged']['response']['nodes']

    for index in sorted(inputs, key=work, reverse=True):
        lane = min(range(len(CPUS)), key=weights.__getitem__)
        schedule[lane].append(index)
        weights[lane] += work(index)
    write(PLAN, dict(runner=sha(Path(__file__)), cases=sha(CASES), probe=sha(PROBE),
                     replay=sha(REPLAY), previous=sha(PREVIOUS_RUN), harness=sha(HARNESS),
                     schedule=schedule, cpus=CPUS, inputs=inputs, estimated_nodes=weights,
                     policy='At the replay child, order the highest forced Net 4 D1 score first. '
                            'Freeze by lexicographic UCI for ties. Charge all D1-D3 probe nodes.',
                     gate='At least two mistakes improve by at least 30 cp at both Stockfish depths, '
                          'including the independent holdout. Controls have no 30 cp regression at '
                          'both depths and at most one lower completed depth. This gates a live trigger '
                          'investigation. It is a position screen with archived probe sites.'))


def worker(lane, build):
    plan = read(PLAN)
    for key, path in (('runner',Path(__file__)),('cases',CASES),('probe',PROBE),
                      ('replay',REPLAY),('previous',PREVIOUS_RUN),('harness',HARNESS)):
        assert plan[key] == sha(path)
    previous = read(REPLAY)
    assert previous['oracle'] == sha(STOCKFISH)
    import frozen_shallow_order as replay
    replay.WATCH = tuple(previous['watch_order'])
    cases = read(CASES)['cases']
    old = read(PREVIOUS_RUN)['results']
    archive = games()
    pin(plan['cpus'][lane])
    package = ROOT / 'engines' / build
    assert all(sha(package / name) == checksum for name, checksum in previous['packages'][build]['diagnostics'].items())
    for key in tuple(os.environ):
        if key.upper().startswith('SAGE_'):
            del os.environ[key]
    os.environ['NUMBA_CACHE_DIR'] = str(package / f'numba-cache-{lane}')
    helpers = (instrument.AUDIT, ROOT.parent / 'net4-v9-search-loss-audit')
    sys.path[:] = [str(package), *(entry for entry in sys.path if Path(entry).resolve() not in helpers)]

    with chess.engine.SimpleEngine.popen_uci(str(STOCKFISH), cwd=STOCKFISH.parent, timeout=120) as sf:
        sf.configure({'Threads': 1, 'Hash': 64})
        for index in plan['schedule'][lane]:
            case = cases[index]
            if case['arm'] != build:
                continue
            selected = plan['inputs'][str(index)]
            game = archive[case['archive']][case['round']]
            row = replay.run_case(index, {**case, **selected}, game, previous)
            assert row['archive_exact']
            baseline = row['ordinary']
            variant = row['analyses']['shallow_order']
            assert variant['info']['stats']['nodes'] + selected['probe_nodes'] <= case['logged']['response']['nodes'] + 1
            board = chess.Board(game['fen'])
            for move in case['prefix']:
                board.push_uci(move)
            row['grade'] = {}
            for depth in ('20', '22'):
                old_grades = old[index]['row']['grade'][depth]
                assert old[index]['row']['id'] == index
                row['grade'][depth] = {
                    move: old_grades.get(move) or oracle_search(
                        sf, board, chess.engine.Limit(depth=int(depth)), chess.Move.from_uci(move))
                    for move in sorted({baseline['move'], variant['move']})
                }
            row['paired'] = compare(row, baseline, variant, [20, 22])
            assert row['prime'] == old[index]['row']['prime']
            write(ROOT / 'raw' / f'shallow-order-{index}.json', dict(plan=sha(PLAN), lane=lane, row=row))
            print(index, case['round'], case['opening'], case['control'], selected,
                  (baseline['move'], baseline['depth']), (variant['move'], variant['depth']), row['paired'], flush=True)


def run():
    plan = read(PLAN)
    cases = read(CASES)['cases']

    def launch(lane):
        for build in sorted({cases[i]['arm'] for i in plan['schedule'][lane]}):
            with (ROOT / 'raw' / f'shallow-order-lane-{lane}-{build}.log').open('xb') as log:
                subprocess.run([sys.executable, '-B', __file__, 'worker', str(lane), build], cwd=ROOT,
                               stdout=log, stderr=log, check=True, creationflags=subprocess.CREATE_NO_WINDOW)

    with ThreadPoolExecutor(max_workers=len(CPUS)) as pool:
        list(pool.map(launch, range(len(CPUS))))
    results = [read(ROOT / 'raw' / f'shallow-order-{index}.json') for index in plan['inputs']]
    assert all(r['plan'] == sha(PLAN) for r in results)
    write(ROOT / 'shallow-orders.json', dict(plan=sha(PLAN), results=results))


if __name__ == '__main__':
    parser = ArgumentParser()
    parser.add_argument('mode', choices=('freeze', 'run', 'worker'))
    parser.add_argument('lane', type=int, nargs='?')
    parser.add_argument('build', nargs='?')
    args = parser.parse_args()
    if args.mode == 'freeze':
        freeze()
    elif args.mode == 'run':
        run()
    else:
        worker(args.lane, args.build)
"""Select and independently grade attacks from the archived 120+0.5 v9 match."""

from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from itertools import chain
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
PRIOR = ROOT.parent / 'net4-v9-search-loss-audit'
sys.path.insert(0, str(PRIOR))
from nominate import CPUS, MATCH, ORACLE_SHA, STOCKFISH, chess, load_games, oracle_search, pin, read, sha, write

VALUES = dict(zip(range(1, 7), (100, 320, 330, 500, 900, 0)))


def balance(board, side):
    return sum(value * (len(board.pieces(piece, side)) - len(board.pieces(piece, not side)))
               for piece, value in VALUES.items())


def shape(board, future, values):
    turn = board.turn
    start = balance(board, turn)
    original = future[0]
    near_king = chess.square_distance(board.king(not turn), original.to_square) <= 2
    piece_moved = board.piece_type_at(original.from_square)
    follow = board.copy(stack=False)
    losses = []
    checks = []
    recapture = None
    for offset, move in enumerate(future):
        if offset % 2 == 0:
            checks.append(follow.gives_check(move))
        elif recapture is None and follow.is_capture(move) and move.to_square == original.to_square:
            recapture = offset
        follow.push(move)
        losses.append(balance(follow, turn) - start)
    if min(losses[2:]) > -values['material_cost']:
        return None
    if any(checks) and (near_king or checks[0] or recapture is not None):
        return dict(kind='attack', material=losses, checks=checks, recaptured=recapture)
    if recapture is not None and piece_moved in (chess.KNIGHT, chess.BISHOP, chess.ROOK, chess.QUEEN):
        return dict(kind='offer', material=losses, checks=checks, recaptured=recapture)
    return None


def freeze():
    config = dict(material_cost=190, max_absolute_ply=130, min_pieces=16, min_sage_depth=9,
                  line_plies=6, scout_nodes=64_000, depths=[20, 24], shortlist_caps={'suspect':12, 'sound':18},
                  bad=dict(min_best=-125, max_best=300, max_played=-100, min_gap=85),
                  sound=dict(min_played=-100, max_played=300, max_gap=35), replay_caps={'suspect':6, 'sound':6})
    assert sha(STOCKFISH) == ORACLE_SHA
    write(ROOT / 'plan.json', dict(**config, cpus=CPUS, threads=1, hash_mib=64, stockfish_sha256=ORACLE_SHA,
                                  match_sha256=sha(MATCH / 'SUMMARY.json'), match_plan_sha256=sha(MATCH / 'plan.json'),
                                  previous_plan_sha256=sha(PRIOR / 'plan.json'), harness_sha256=sha(ROOT / 'audit.py')))
    cases, counts = {}, Counter()
    games = load_games()
    for rnd, game in sorted(games.items()):
        board = chess.Board(game['fen'])
        rows = game['moves']
        moves = [chess.Move.from_uci(row['response']['move']) for row in rows]
        for index, (move, played) in enumerate(zip(moves, rows, strict=True)):
            assert board.fen() == played['request']['fen'] and move in board.legal_moves
            future = moves[index:index+config['line_plies']]
            if (len(future) == config['line_plies'] and board.ply() <= config['max_absolute_ply']
                    and len(board.piece_map()) >= config['min_pieces'] and played['engine'] == game['arm']
                    and played['response']['depth'] >= config['min_sage_depth'] and not played['response']['tablebase']):
                counts['eligible_moves'] += 1
                motif = shape(board, future, config)
                if motif:
                    counts[motif['kind']] += 1
                    key = (board.epd(), move.uci())
                    archived = dict(round=rnd, ply=board.ply(), arm=game['arm'], game_score=game['score'])
                    if key not in cases:
                        cases[key] = dict(id=len(cases), opening=game['opening'], **archived, fen=board.fen(),
                                          san=board.san(move), played=move.uci(), search=played['response'],
                                          history_root=game['fen'], prefix=[m.uci() for m in moves[:index]],
                                          actual_next=[m.uci() for m in future[1:]], motif=motif, copies=[])
                    cases[key]['copies'].append(archived)
            board.push(move)
    write(ROOT / 'cases.json', dict(games=len(games), counts=dict(counts), cases=list(cases.values())))
    print(len(games), counts, len(cases), flush=True)


def position(case, suffix=()):
    board = chess.Board(case['history_root'])
    for move in case['prefix']:
        board.push_uci(move)
    assert board.fen() == case['fen']
    for move in suffix:
        board.push_uci(move)
    return board


def configure(sf, plan):
    sf.configure({'Threads':plan['threads'], 'Hash':plan['hash_mib']})


def scout(lane, plan, cases, sf):
    limit = chess.engine.Limit(nodes=plan['scout_nodes'])
    results = []
    for case in cases[lane::len(CPUS)]:
        board = position(case)
        best = oracle_search(sf, board, limit)
        played = oracle_search(sf, board, limit, chess.Move.from_uci(case['played']))
        results.append(dict(id=case['id'], best=best, played=played))
    return results


def alternate_openings(rows, cases):
    seen, first, later = set(), [], []
    for record in rows:
        opening = cases[record['id']]['opening']
        (later if opening in seen else first).append(record)
        seen.add(opening)
    return first + later


def shortlist(plan, cases, scouts):
    suspects, sound = [], []
    for row in scouts:
        best, played = row['best']['cp'], row['played']['cp']
        gap = best - played
        if -200 <= best <= 340 and played <= -50 and gap >= 60:
            suspects.append({**row, 'group':'suspect'})
        elif cases[row['id']]['motif']['kind'] == 'attack' and -130 <= played <= 330 and gap <= 50:
            sound.append({**row, 'group':'sound'})
    suspects.sort(key=lambda row:(cases[row['id']]['motif']['kind']!='attack',
                                  row['played']['cp']-row['best']['cp'], row['id']))
    sound.sort(key=lambda row:(abs(row['played']['cp']), row['id']))
    return list(chain.from_iterable(alternate_openings(rows, cases)[:plan['shortlist_caps'][group]]
                                    for group, rows in [('suspect', suspects), ('sound', sound)]))


def confirm(lane, plan, cases, sf):
    slots = read(ROOT/'shortlist.json')['rows'][lane::len(CPUS)]
    results = []
    for slot in slots:
        case = cases[slot['id']]
        board = position(case)
        played_move = chess.Move.from_uci(case['played'])
        scores = {}
        for depth in plan['depths']:
            limit = chess.engine.Limit(depth=depth)
            best = oracle_search(sf, board, limit)
            played = oracle_search(sf, board, limit, played_move)
            assert all(x['depth'] == depth and not x['bounded'] for x in (best, played))
            board.push(played_move)
            defence = oracle_search(sf, board, limit)
            board.pop()
            assert defence['depth'] == depth and not defence['bounded']
            scores[depth] = dict(best=best, played=played, defence=defence)
        results.append(dict(id=case['id'], group=slot['group'], scores=scores))
        print(case['id'], case['opening'], case['san'], [(d,v['best']['cp'],v['played']['cp'],v['defence']['move'],v['defence']['cp'])
                                                      for d,v in scores.items()],flush=True)
    return results


def worker(phase, lane):
    pin(CPUS[lane])
    plan = read(ROOT/'plan.json')
    assert plan['harness_sha256'] == sha(ROOT/'audit.py') and sha(STOCKFISH) == plan['stockfish_sha256']
    cases = read(ROOT/'cases.json')['cases']
    with chess.engine.SimpleEngine.popen_uci(str(STOCKFISH), cwd=STOCKFISH.parent, timeout=120) as sf:
        configure(sf, plan)
        results = {'scout':scout,'confirm':confirm}[phase](lane, plan, cases, sf)
        write(ROOT/'raw'/f'{phase}-{lane}.json', dict(cpu=CPUS[lane], engine=sf.id,
                                                   plan_sha256=sha(ROOT/'plan.json'), rows=results))


def run_lanes(phase):
    def launch(lane):
        with (ROOT/'raw'/f'{phase}-{lane}.log').open('xb') as log:
            subprocess.run([sys.executable, '-B', str(ROOT/'audit.py'), phase, str(lane)], cwd=ROOT,
                           stdout=log, stderr=log, check=True, creationflags=subprocess.CREATE_NO_WINDOW)

    with ThreadPoolExecutor(max_workers=len(CPUS)) as pool:
        list(pool.map(launch, range(len(CPUS))))
    results = [read(ROOT/'raw'/f'{phase}-{lane}.json') for lane in range(len(CPUS))]
    assert all(row['plan_sha256']==sha(ROOT/'plan.json') for row in results)
    return list(chain.from_iterable(row['rows'] for row in results))


def choose(plan, cases, confirmations):
    results = []
    for row in confirmations:
        grades = list(row['scores'].values())
        bad = plan['bad']
        good = plan['sound']
        if all(bad['min_best'] <= x['best']['cp'] <= bad['max_best'] and x['played']['cp'] <= bad['max_played']
               and x['best']['cp']-x['played']['cp'] >= bad['min_gap'] and x['defence']['cp']>=100 for x in grades):
            classification = 'suspect'
        elif all(good['min_played']<=x['played']['cp']<=good['max_played'] and x['best']['cp']-x['played']['cp']<=good['max_gap']
                 and x['defence']['cp']<=125 for x in grades) and cases[row['id']]['motif']['kind']=='attack':
            classification='sound'
        else:
            classification='unresolved'
        results.append({**row,'classification':classification})
    replays = []
    for group in ('suspect','sound'):
        rows = sorted((row for row in results if row['classification']==group), key=lambda row:row['id'])
        replays.extend(alternate_openings(rows,cases)[:plan['replay_caps'][group]])
    return dict(counts=dict(Counter(row['classification'] for row in results)), cases=results, replay=replays)


def run():
    freeze()
    plan=read(ROOT/'plan.json')
    cases=read(ROOT/'cases.json')['cases']
    scouts=run_lanes('scout')
    assert sorted(row['id'] for row in scouts)==list(range(len(cases)))
    short=shortlist(plan,cases,scouts)
    write(ROOT/'shortlist.json',dict(rows=short))
    confirmations=run_lanes('confirm')
    assert sorted(row['id'] for row in short)==sorted(row['id'] for row in confirmations)
    results=choose(plan,cases,confirmations)
    write(ROOT/'graded.json',results)
    print(results['counts'], [(x['id'],x['classification']) for x in results['replay']],flush=True)


if __name__=='__main__':
    if len(sys.argv)==3:
        worker(sys.argv[1],int(sys.argv[2]))
    else:
        run()

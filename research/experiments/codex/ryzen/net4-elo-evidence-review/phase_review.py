"""Summarize sustained score agreement in completed Sage vs v9 games."""
from collections import Counter, defaultdict
from pathlib import Path
import random
import statistics
import sys

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent / 'net4-v9-reply-access'))
import scout
from scout import read, sha, write


def first_agreement(game, threshold=100, length=3):
    first = {}
    last = None
    count = 0
    for white, black in zip(game['moves'], game['moves'][1:]):
        if white['ply'] % 2:
            continue
        assert white['side'] == 'white' and black['side'] == 'black'
        assert white['ply'] + 1 == black['ply']
        move = white['ply'] // 2 + 1
        assert int(white['request']['fen'].split()[-1]) == move
        assert int(black['request']['fen'].split()[-1]) == move
        winner = None
        w = white['response']['score_cp']
        b = black['response']['score_cp']
        if w is not None and b is not None:
            if w >= threshold and b <= -threshold:
                winner = white['engine']
            if b >= threshold and w <= -threshold:
                winner = black['engine']
        count = count + 1 if winner == last else 1
        last = winner
        if winner and count == length:
            first.setdefault('v9' if winner == 'v9' else 'Sage', move)
    return first


def opening_interval(values):
    rng = random.Random(1718)
    n = len(values)
    draws = sorted(sum(rng.choices(values, k=n)) / n for _ in range(20000))
    return dict(mean=statistics.mean(values), percentile95=[draws[499], draws[19499]])


def summarize(rows, cutoff=40):
    blocks = defaultdict(list)
    counts = {}
    for name in ('v9', 'Sage'):
        subset = [r for r in rows if r['first'].get(name, 999) <= cutoff]
        counts[name] = dict(games=len(subset), sage_scores=dict(Counter(r['score'] for r in subset)))
    no_lead = [r for r in rows if min(r['first'].values(), default=999) > cutoff]
    for row in rows:
        lead = int(row['first'].get('v9',999) <= cutoff) - int(row['first'].get('Sage',999) <= cutoff)
        blocks[row['fen']].append(lead)
    return dict(counts=counts, neither=dict(Counter(r['score'] for r in no_lead)),
                games=len(rows), openings=len(blocks),
                difference=opening_interval([statistics.mean(blocks[fen]) for fen in sorted(blocks)]))


def run():
    rows = []
    sources = {}
    raw = []
    for name, source in scout.ARCHIVES.items():
        games = scout.games(name)
        sources[name] = dict(match=source.parent.name, plan=sha(source/'plan.json'), summary=sha(source/'SUMMARY.json'))
        for lane in read(source/'SUMMARY.json')['lanes']:
            path = source / ('cpu' + str(lane['cpu'])) / 'verification.json'
            verification = read(path)
            assert all(games[g['round']]['fen'] == g['fen'] for g in verification['games'])
            sources[name][path.parent.name] = sha(path)
        for game in games.values():
            raw.append(game)
            rows.append(dict(archive=name, arm=game['arm'], opening=game['opening'], fen=game['fen'],
                             sage_white=game['white']!='v9', round=game['round'], score=game['score'],
                             first=first_agreement(game)))
    assert len(rows)==192 and Counter(Counter(r['fen'] for r in rows).values()) == {4:48}
    assert all(len({(r['arm'],r['sage_white']) for r in rows if r['fen']==fen}) == 4 for fen in {r['fen'] for r in rows})
    all_games = {cutoff:summarize(rows,cutoff) for cutoff in (20,30,40)}
    arms = {name:summarize([r for r in rows if r['archive']==name]) for name in sources}
    arms['pin_only'] = summarize([r for r in rows if r['arm']=='pin'])
    arms['challengers'] = summarize([r for r in rows if r['arm']!='pin'])
    excluded = {g['fen'] for g in raw if any(abs(r['response']['score_cp'])>50 for r in g['moves'][:2])}
    arms['both_initial_scores_within_50_across_block'] = summarize([r for r in rows if r['fen'] not in excluded])
    sensitivity = []
    for threshold in (70,100,150):
        for span in (2,3,4):
            agreements = [first_agreement(g, threshold, span) for g in raw]
            sensitivity.append(dict(threshold=threshold, length=span,
                                    counts={name:sum(item.get(name,999)<=40 for item in agreements) for name in ('Sage','v9')}))
    write(ROOT/'phase-results.json',dict(script=sha(Path(__file__)),sources=sources,all_games=all_games,
                                         strata=arms,sensitivity=sensitivity,games=rows))
    print(all_games[40])
    print(arms['both_initial_scores_within_50_across_block'])


if __name__=='__main__':
    run()

"""Cross-check hard-stop diagnostics against the three completed match archives."""
from collections import Counter, defaultdict
import json
from pathlib import Path
import re
from statistics import median

from combined_cohort import ROOT, SOURCES, games
from scout import read, sha, write

TRACE = re.compile(r'\bS3E ([a-h][1-8][a-h][1-8][qrbn]?) d(\d+) s(-?\d+) n(\d+) t(\d+[.]?\d*) stop([01])\b')
SAGE = {'pin','pawn-key','faster','combined'}


def flag(trace, row):
    response = row['response']
    key = (response['move'], response['depth'], response['score_cp'], response['nodes'])
    candidates = trace.get(key, [])
    # The wire wall time includes the engine's printed time plus request and
    # diagnostic I/O. Avoid attributing a different search with the same tuple.
    feasible = [(ms, stop) for ms, stop in candidates if -0.05 <= row['elapsed_ms'] - ms <= 20]
    states = {stop for _,stop in feasible}
    return states.pop() if len(states)==1 else None


def summarize(rows):
    matched = [r for r in rows if r['stop'] is not None]
    stops = [r for r in matched if r['stop']]
    return dict(decisions=len(rows), matched=len(matched), hard_stops=len(stops),
                matched_hard_stop_rate=len(stops)/len(matched) if matched else None,
                low_clock_stops=sum(r['clock_before_ms']<5000 for r in stops),
                median_clock_before_stop_ms=median(r['clock_before_ms'] for r in stops) if stops else None)


def run():
    archives = games()
    cases = read(ROOT / 'cases.json')['cases']
    sources = {}
    rows = []
    reserves = defaultdict(list)
    for name, source in SOURCES.items():
        for lane in sorted(source.glob('cpu*')):
            match = lane / 'match.jsonl'
            stderr = source / f'{lane.name}-job.log'
            if not match.is_file():
                continue
            sources[f'{name}/{lane.name}'] = dict(match=sha(match), process_log=sha(stderr))
            trace = defaultdict(list)
            for move, depth, cp, nodes, ms, stop in TRACE.findall(stderr.read_text(encoding='utf-8-sig', errors='replace')):
                trace[(move,int(depth),int(cp),int(nodes))].append((float(ms),int(stop)))
            by_game = {}
            with match.open(encoding='utf-8') as log:
                for row in map(json.loads,log):
                    if row['event']!='move' or row['engine'] not in SAGE:
                        continue
                    game = archives[name][row['pair']]
                    assert row['failure'] is None
                    perspective = game['score'] if row['engine']==game['arm'] else 1-game['score']
                    by_game[(row['pair'],row['engine'])] = (perspective,row['after_ms'])
                    valid = row['response']['nodes'] and row['response']['depth'] and row['response']['score_cp'] is not None
                    if valid and not row['response']['fallback'] and not row['response']['tablebase']:
                        stop = flag(trace,row)
                        rows.append(dict(archive=name, round=row['pair'], arm=row['engine'], ply=row['ply'],
                                         move=row['response']['move'], score=perspective,
                                         stop=stop, clock_before_ms=row['request']['time_left_ms']))
            for (round_id,arm),(score,last) in by_game.items():
                reserves[name].append(dict(round=round_id,arm=arm,score=score,time_after_own_last_move_ms=last))
    lookup = {(r['archive'],r['round'],r['arm'],r['ply']):r for r in rows}
    targeted = []
    for index,case in enumerate(cases):
        row = lookup.get((case['archive'],case['round'],case['arm'],case['ply']))
        if row is not None:
            assert row['move']==case['logged']['response']['move']
        targeted.append(dict(index=index,opening=case['opening'],control=case['control'],log=row))
    totals = {}
    for name in SOURCES:
        subset = [r for r in rows if r['archive']==name]
        totals[name] = dict(all=summarize(subset), by_outcome={
            str(score):summarize([r for r in subset if r['score']==score]) for score in (0,0.5,1)})
    write(ROOT / 'match-clock-audit.json', dict(script=sha(Path(__file__)),sources=sources,
          denominator='Sage moves with recorded depth, cp and nonzero nodes, excluding fallbacks and tablebase moves.',
          matching='Within a pinned lane match on engine move, depth, score and nodes. Match printed ms '
                   'within -0.05 to +20 ms of wire elapsed overhead and reject disagreement on stop.',
          totals=totals, cases=targeted, last_clocks=reserves, move_records=rows))
    print(json.dumps(totals,indent=2))
    print('confirmed mistakes:', Counter(r['log']['stop'] if r['log'] else None for r in targeted if not r['control']))
    print('controls:', Counter(r['log']['stop'] if r['log'] else None for r in targeted if r['control']))
    for name, finished in reserves.items():
        losses = [r for r in finished if r['score']==0]
        print(name, 'losses with 15 s reserve:', sum(r['time_after_own_last_move_ms']>=15000 for r in losses), '/',len(losses))


if __name__=='__main__':
    run()
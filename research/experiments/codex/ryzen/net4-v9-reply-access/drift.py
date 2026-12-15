"""Check exploratory gradual declines without mixing them into the frozen reply cohort."""
from pathlib import Path

from scout import ARCHIVES, CPUS, ROOT, STOCKFISH, chess, games, oracle_search, pin, read, sha, write


def windows(scout):
    rows = scout['scored']
    if len(rows) < 12 or sum(r['best'] <= -125 for r in rows[-5:]) < 4:
        return []
    for i in range(len(rows)-8):
        if rows[i]['best'] < -75 or sum(r['best'] >= -75 for r in rows[i:i+3]) < 2:
            continue
        end = next((j for j in range(i+4,len(rows)-3) if all(r['best']<=-125 for r in rows[j:j+4])),None)
        if end is None or end-i < 8:
            continue
        group=rows[i:end+1]
        if max(r['gap'] for r in group) >= 70:
            continue
        if any(a['best']-b['best']>=70 for a,b in zip(group,group[1:])):
            continue
        yield group


def run():
    plan = read(ROOT/'plan.json')
    pin(CPUS[-1])
    assert sha(STOCKFISH) == plan['oracle']
    scouts = []
    for lane in range(len(CPUS)):
        raw=read(ROOT/'raw'/f'scout-{lane}.json')
        assert raw['plan']==sha(ROOT/'plan.json')
        scouts.extend(g for g in raw['games'] if not g['control'] and not g['cases'])
    schedule=[]
    for archive in ARCHIVES:
        candidates=[]
        for game in scouts:
            if game['archive'] != archive:
                continue
            choices=list(windows(game))
            if choices:
                candidates.append((game,max(choices,key=len)))
        used=set()
        for game, rows in sorted(candidates,key=lambda pair:(-len(pair[1]),pair[0]['round'])):
            opening=game['opening']
            if opening in used:
                continue
            used.add(opening)
            schedule.append(dict(archive=archive,round=game['round'],opening=opening,scout=rows))
            if len(used)==2:
                break
    report = ROOT/'drift-plan.json'
    assert not report.exists()
    write(report,dict(harness=sha(Path(__file__)),scout=sha(ROOT/'plan.json'),schedule=schedule,
                      oracle=sha(STOCKFISH),depths=[20,22], selection='Longest two distinct opening windows per archive. Pick first, middle and last decisions.'))
    archive_games={a:games(a) for a in ARCHIVES}
    with chess.engine.SimpleEngine.popen_uci(str(STOCKFISH),cwd=STOCKFISH.parent,timeout=120) as sf:
        sf.configure({'Threads':1,'Hash':64})
        for sample in schedule:
            game=archive_games[sample['archive']][sample['round']]
            window=sample['scout']
            points={r['ply']:r for r in (window[0],window[len(window)//2],window[-1])}
            board=chess.Board(game['fen'])
            grades=[]
            for row in game['moves']:
                move=chess.Move.from_uci(row['response']['move'])
                if row['ply'] in points:
                    assert row['request']['fen']==board.fen()
                    grades.append(dict(turn=points[row['ply']]['turn'], ply=row['ply'],fen=board.fen(),
                                       prefix=[m.uci() for m in board.move_stack], san=board.san(move), scores={}))
                    for depth in (20,22):
                        limit=chess.engine.Limit(depth=depth)
                        best=oracle_search(sf,board,limit)
                        played=best if best['move']==move.uci() else oracle_search(sf,board,limit,move)
                        grades[-1]['scores'][depth]=dict(best=best,played=played)
                board.push(move)
                if len(grades)==len(points):
                    break
            print(sample['archive'],sample['round'],sample['opening'],
                  [(r['turn'],r['san'],[(g['best']['cp'],g['played']['cp']) for g in r['scores'].values()]) for r in grades],flush=True)
            sample['grades']=grades
            write(ROOT/'raw'/f"drift-{sample['archive']}-{sample['round']}.json",sample)
    write(ROOT/'drift.json',dict(plan=sha(report),results=schedule))


if __name__=='__main__':
    run()

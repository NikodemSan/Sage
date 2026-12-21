"""Exercise the new independent replay on the earlier, known Cross result."""
from collections import defaultdict
from pathlib import Path
import io
import json

from combine import stats
from recount import game,load,raw,sha
import prepare as p


def test():
    x=Path(__file__).resolve().parent.parent/'net4-product1024-cross-match'
    e=x/'evidence'
    assert sha(e/'plan.json')=='e5e03b39641598b2eaf2f2d7b01c02f14f2c5dd910a2f424542c2c8eb85398c3'
    plan=load(e/'plan.json')
    summary=load(e/'SUMMARY.json')
    games=[]
    metrics={a:defaultdict(list) for a in ['control','trial']}
    for lane in p.CORES:
        src=e/f'cpu{lane}'
        checks=load(src/'verification.json')
        assert all(sha(src/n)==h for n,h in checks['hashes'].items())
        rows=map(json.loads,raw(src/'match.jsonl').splitlines())
        assert next(rows)['plan_sha256']==summary['plan_sha256']
        pgns=io.StringIO(raw(src/'match.pgn').decode())
        for s,g in zip(plan['schedule'][str(lane)],checks['games'],strict=True):
            games.append(dict(cpu=lane,**game(plan,rows,pgns,s,g,metrics)))
        assert next(rows,None) is None and not pgns.read().strip()
    games.sort(key=lambda row:row['round'])
    result=stats(games,metrics)
    assert result['wdl']['all']==[122,342,136] and result['score']==summary['trial_fraction']
    assert result['pentanomial']==summary['pentanomial']
    assert result['ends']==summary['terminations']
    assert result['decision']=='stop_after_screen'
    out=dict(historical_match='Cross vs Product',observed_wdl=result['wdl']['all'],
             half_points_per_opening=result['pentanomial'],paired_interval=result['paired_95'],
             checked_moves=sum(r['plies'] for r in games),known_result_matched=True,
             raw_plan=summary['plan_sha256'],summary_sha256=sha(e/'SUMMARY.json'))
    print(out)
    p.save(p.R/'historical_check.json',out)


if __name__=='__main__':
    test()

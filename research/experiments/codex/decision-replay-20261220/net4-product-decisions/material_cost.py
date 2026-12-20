"""Post hoc accounting only. Extra seconds ignore the changed game tree and changed later budgets."""
from material import R,read,sha
from collections import Counter,defaultdict
import json,statistics
def measure():
    games=read('games.json')
    rows=read('decisions.json')
    assert sha('decisions.json')==read('verified.json')['sha'] and len(games)==360
    targets=read('targets.json')
    def cost(match):
        group=[x for x in rows if match(x['decision'])]
        positives=[x for x in group if x['primary']]
        first=[x for x in positives if x['decision']['ply']==targets[str(x['round'])]['event']]
        costs=defaultdict(float);counts=Counter();spent=0
        for g in games:
            t=sum(x['elapsed_ms'] for x in g['timeline'] if x['arm']=='trial')
            spent+=t
        for x in group:
            costs[x['round']]+=x['decision']['elapsed_ms']
            counts[x['round']]+=1
        mean=statistics.mean
        total=sum(costs.values())
        return dict(eligible=len(group),games=len(costs),events=len(positives),
          events_by_game_score=dict(Counter(str(x['score']) for x in positives)),
          first=len(first),first_by_game_score=dict(Counter(str(x['score']) for x in first)),
          openings=len({x['opening'] for x in positives}),first_openings=len({x['opening'] for x in first}),
          first_under_20s=sum(x['decision']['before_ms']<20000 for x in first),
          median_first_clock_s=statistics.median(x['decision']['before_ms'] for x in first)/1000,
          mean_s_affected_games=mean(costs.values())/1000,median_s_affected_games=statistics.median(costs.values())/1000,
          mean_decisions_affected=mean(counts.values()),mean_s_all_games=total/len(games)/1000,
          mean_add_3x_s_affected=2*mean(costs.values())/1000,mean_add_3x_s_all=2*total/len(games)/1000,
          share_spent=total/spent)
    result=dict(high_late=cost(lambda d:d['pc']>=21 and d['own']>20),
                high_early=cost(lambda d:d['pc']>=21 and d['own']<=20),
                mid_late=cost(lambda d:9<=d['pc']<=20 and d['own']>20),
                inputs={k:sha(k) for k in ('games.json','decisions.json','material_cost.py','material.py','targets.json')})
    out=R/'material-cost.json'
    if out.exists() and out.stat().st_size:assert read(out.name)==result
    else:
        with out.open('w',encoding='utf8',newline='\n') as f:json.dump(result,f,sort_keys=True,indent=2)
    print(result['high_late'])
if __name__=='__main__':measure()

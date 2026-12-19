"""Verify actual budgets and measure clock delivery from all move records."""
import json, math
from statistics import mean

def expected(ms, ply, turn, arm):
    tl = max(ms-150,50)
    base = min(tl / max(14,32-ply//4) + 450, tl/4)
    hard = min(tl*.40,4*base)
    if tl < 3000:
        base, hard = min(base,tl*.08), min(hard,tl*.20)
    if arm=='frontload' and ms>=15000:
        rate = {11:124,12:118,13:112,14:106}.get(turn,130 if turn<=10 else 88 if 21<=turn<=35 else 100)
        base = min(tl/4,base*rate/100)
    return max(5,base), max(10,hard)

def check(row,turn):
    r=row['response']
    if row['failure'] or r['tablebase'] or row['request']['time_left_ms']<100:
        return
    soft,hard=expected(row['request']['time_left_ms'],row['ply'],turn,row['engine'])
    assert math.isclose(r['soft_ms'],soft) and math.isclose(r['hard_ms'],hard)

def measure(out,plan):
    arms=['pin','frontload']
    games=[]
    for cpu in plan['lanes']:
        moves={a:[] for a in arms}
        for row in map(json.loads,(out/f'cpu{cpu}/match.jsonl').read_bytes().splitlines()):
            if row['event']=='move':
                cur=moves[row['engine']]
                cur.append(row)
                check(row,len(cur))
            if row['event']=='game':
                games.append(moves)
                moves={a:[] for a in arms}
        assert not any(moves.values())
    assert len(games)==plan['games_planned']
    result={}
    for n in [10,15,20,30,35,40,50,60]:
        ready=[g for g in games if min(map(len,g.values()))>=n]
        if not ready:continue
        usage={a:mean(sum(r['elapsed_ms'] for r in g[a][:n])/1000 for g in ready) for a in arms}
        result[str(n)]=dict(games=len(ready),mean_seconds=usage,extra_seconds=usage['frontload']-usage['pin'])
    delivered='10' in result and 3<=result['10']['extra_seconds']<=10
    for a in arms:
        rows=[r for g in games for r in g[a]]
        result[a]=dict(calls=len(rows),partial=sum(bool(r['response'].get('partial')) for r in rows),
                       games_under_3s=sum(any(r['before_ms']<3000 for r in g[a]) for g in games),
                       min_before_ms=min((r['before_ms'] for r in rows),default=None),
                       after_turn_40=sum(len(g[a][40:]) for g in games))
    result['delivered']=delivered
    return result

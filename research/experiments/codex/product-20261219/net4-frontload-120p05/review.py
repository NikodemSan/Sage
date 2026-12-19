"""Recheck the frozen replay and independently recount games, pairs and clock delivery."""
from collections import Counter, defaultdict
from contextlib import redirect_stdout
from statistics import mean
import io, json, math
from runner import ROOT, sha, read_json, verify, summary

out=ROOT/'evidence'
plan=read_json(out/'plan.json')
s=read_json(out/'SUMMARY.json')
assert sha(out/'plan.json')==s['plan_sha256']=='03a432e44b9c9a01102e3ecb6de311b57049a71858fa46c289d8973264317742'
def capture(fn,*args):
    buf=io.StringIO()
    with redirect_stdout(buf): fn(*args)
    return json.loads(buf.getvalue())
games={}
pairs=defaultdict(list)
wdl=Counter()
by_side=defaultdict(Counter)
terms=Counter()
arms=('frontload','pin')
for cpu in plan['lanes']:
    lane=out/f'cpu{cpu}'
    replay=capture(verify,ROOT/'engines',out,cpu)
    assert replay==read_json(lane/'verification.json')
    assert replay['hashes']=={f:sha(lane/f) for f in ['match.jsonl','match.pgn']}
    log=iter(map(json.loads,(lane/'match.jsonl').read_bytes().splitlines()))
    assert next(log)['cpu']==cpu
    for game in plan['schedule'][str(cpu)]:
        idx=game['round']
        assert idx not in games
        assert all(next(log)['accepted'] for _ in range(2))
        moves=[]
        for r in log:
            if r['event']=='game': break
            assert r['event']=='move' and r['pair']==idx and not r['failure'] and not r['response']['fallback']
            moves.append(r)
        assert len(moves)==r['played'] and r['pair']==idx
        side='white' if game['white']=='frontload' else 'black'
        white_score={'1-0':1,'0-1':0,'1/2-1/2':.5}[r['result']]
        score=white_score if side=='white' else 1-white_score
        assert score==r['sage_score']
        label={1:'win',0:'loss',.5:'draw'}[score]
        wdl[label]+=1
        by_side[side][label]+=1
        terms[r['termination']]+=1
        games[idx]={a:[m for m in moves if m['engine']==a] for a in arms}
        pairs[game['opening']].append((side,score,moves))
    assert next(log,None) is None
assert capture(summary,out)==s
assert len(games)==72 and len(pairs)==36 and s['terminations']==terms and s['frontload_wdl']==wdl
assert (wdl['win']+.5*wdl['draw'])/72==s['frontload_score']
pair_results=Counter()
first_diff=Counter()
first=Counter()
for name,group in pairs.items():
    (side,a,x),(other,b,y)=group
    assert side!=other and [a,b]==s['paired_opening_scores'][name]
    pair_results['ahead' if a+b>1 else 'behind' if a+b<1 else 'level']+=1
    for i,(u,v) in enumerate(zip(x,y)):
        assert u['request']['fen']==v['request']['fen'] and u['engine']!=v['engine']
        m,n=(u['response'],v['response']) if u['engine']=='frontload' else (v['response'],u['response'])
        if not i:
            first['same_nodes']+=m['nodes']==n['nodes']
            first['deeper']+=m['depth']>n['depth']
            first['same_move']+=m['move']==n['move']
        if m['move']!=n['move']:
            first_diff['own_1_10' if i<20 else 'later']+=1
            break
    else:
        assert len(x)==len(y)
        first_diff['identical']+=1
def delta(g,n):
    return (g['pin'][n-1]['after_ms']-g['frontload'][n-1]['after_ms'])/1000
at40=[g for g in games.values() if min(map(len,g.values()))>=40]
long={}
for n in [10,15,20,30,35,40,50,60]:
    diffs=[delta(g,n) for g in games.values() if min(map(len,g.values()))>=n]
    assert len(diffs)==s['clock'][str(n)]['games']
    assert math.isclose(mean(diffs),s['clock'][str(n)]['extra_seconds'],abs_tol=1e-8)
    if n<=40:long[n]=mean(delta(g,n) for g in at40)
def phase(lo,hi):
    rows={a:[m for g in at40 for m in g[a][lo-1:hi]] for a in arms}
    totals={a:sum(r['response']['nodes'] for r in rows[a]) for a in arms}
    depths={a:mean(r['response']['depth'] for r in rows[a]) for a in arms}
    return dict(nodes=totals,node_delta_pct=100*(totals['frontload']/totals['pin']-1),depths=depths)
print(json.dumps(dict(plan=s['plan_sha256'],summary=sha(out/'SUMMARY.json'),games=len(games),
    moves=sum(len(arr) for g in games.values() for arr in g.values()),wdl=wdl,by_side=by_side,terms=terms,
    pairs=pair_results,first_decision=first,first_difference=first_diff,
    score_interval_as_elo=[400*math.log10(p/(1-p)) for p in s['bootstrap_95_score_interval']],
    games_reaching_40=len(at40),extra_seconds_at40_cohort=long,
    early_at40_cohort=phase(1,10),later_at40_cohort=phase(21,35)),indent=2))

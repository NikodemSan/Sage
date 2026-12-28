"""Descriptive in-game cost, separating the matched opening call from later play.

Run after combine.py. These measures do not change the prespecified game decision.
"""
from collections import Counter,defaultdict
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
import statistics
import sys
from recount import raw, load, sha
from prepare import save
import json

R=Path(__file__).resolve().parent
ARMS=('control','trial')


def stats(rows):
    calls=[r for r in rows if (r['response']['nodes'] or 0)>0]
    assert calls and all(not r['failure'] and not r['response']['fallback'] for r in rows)
    nodes=sum(r['response']['nodes'] for r in calls)
    ms=sum(r['elapsed_ms'] for r in calls)
    d=[r['response']['depth'] for r in calls]
    return dict(calls=len(rows),searches=len(calls),nodes=nodes,ms=ms,nps=nodes*1000/ms,
                depth=statistics.mean(d),mean_nodes=nodes/len(calls),mean_ms=ms/len(calls),
                min_clock=min(r['before_ms'] for r in calls))


def compare(arm_rows):
    v={a:stats(arm_rows[a]) for a in ARMS}
    c,t=(v[a] for a in ARMS)
    return dict(v,nps_ratio=t['nps']/c['nps'],depth_difference=t['depth']-c['depth'],
                mean_nodes_ratio=t['mean_nodes']/c['mean_nodes'],mean_time_ratio=t['mean_ms']/c['mean_ms'])


def go(phase):
    assert phase in ('first','both')
    result=load(R/(phase+'-result.json'))
    rounds=load(R/(phase+'-scores.json'))['rounds']
    assert len(rounds)==result['games']==(300 if phase=='first' else 600)
    calls=defaultdict(list)
    inputs={}
    launches={}
    for h in ['first','second'][:1+int(phase=='both')]:
        loc=R/h/'evidence'
        launches[h]=load(loc/'launch-verification.json')['utc']
        summary=load(loc/'SUMMARY.json')
        assert summary['usable_as_strength_screen']
        for lane in summary['lanes']:
            p=loc/f"cpu{lane['cpu']}"/'match.jsonl'
            k=p.relative_to(R).as_posix()
            inputs[k]=sha(p)
            assert inputs[k]==lane['hashes']['match.jsonl']
            for line in raw(p).splitlines():
                e=json.loads(line)
                if e['event']=='move':
                    calls[e['pair']].append(e)
    allcalls=defaultdict(list)
    openings=defaultdict(list)
    for q in rounds:
        rows=calls[q['round']]
        assert len(rows)==q['plies'] and rows[0]['request']['fen']==q['fen']
        assert rows[0]['ply']==16 and rows[0]['before_ms']==10000 and rows[0]['side']=='white'
        assert q['white']==(rows[0]['engine']=='trial')
        for r in rows:
            allcalls[r['engine']].append(r)
        openings[rows[0]['engine']].append(rows[0])
    assert len(calls)==len(rounds)
    common=[]
    movement=Counter()
    for a,b in zip(rounds[::2],rounds[1::2],strict=True):
        assert a['fen']==b['fen'] and a['white']!=b['white'] and a['cpu']==b['cpu']
        c,t=[calls[q['round']] for q in ((a,b) if b['white'] else (b,a))]
        line=0
        for u,v in zip(c,t):
            assert u['request']['fen']==v['request']['fen']
            if u['response']['move']!=v['response']['move']:
                break
            line+=1
        common.append(line)
        d=t[0]['response']['depth']-c[0]['response']['depth']
        movement['deeper' if d>0 else 'shallower' if d<0 else 'equal']+=1
    assert all(len(openings[k])==len(common) for k in ARMS)
    assert all(u['request']==v['request'] for u,v in zip(*[openings[k] for k in ARMS],strict=True))
    steps={}
    for name,lo,hi in [('opening_10',16,36),('following_10',36,56),('following_20',56,96),('late',96,600)]:
        steps[name]=compare({a:[r for r in allcalls[a] if lo<=r['ply']<hi] for a in ARMS})
    actual=compare(allcalls)
    initial=compare(openings)
    per_lane={}
    for cpu in [0,2,4,6,8,10]:
        values=defaultdict(list)
        for q in rounds:
            if q['cpu']==cpu:
                for r in calls[q['round']]:
                    values[r['engine']].append(r)
        per_lane[cpu]=compare(values)
    report=dict(script=sha(R/'readout.py'),phase=phase,streams=inputs,launches=launches,
          pairs=len(common),first_moves_different=common.count(0),first_depth=movement,
          identical_prefix_plies=common,median_shared_prefix=statistics.median(common),
          all=actual,first=initial,periods=steps,lanes=per_lane)
    for arm in ARMS:
        assert actual[arm]['calls']==result['performance'][arm]['ms']['count']
        assert actual[arm]['nodes']==result['performance'][arm]['nodes']['total']
    save(R/(phase+'-readout.json'),report)
    print('All',actual['nps_ratio'],actual['depth_difference'],'First',initial['nps_ratio'],
          initial['depth_difference'],movement,common.count(0),'different first moves')


if __name__=='__main__':
    go(*sys.argv[1:])

"""Recount raw evidence, retaining all positions and resampling entire games."""
from pathlib import Path
import csv, json
import numpy as np
from setup_stage import ARMS, CPUS, MODELS, OUT, read, sha
from runner import verify

def grade_delta(row,c,r):
    moves=[row['choices'][a]['move'] for a in (c,r)]
    if moves[0]==moves[1]:return 0,0.
    x,y=[row['grades'][u] for u in moves]
    clip=lambda z:min(300,max(-300,z['cp']))
    value=lambda z:(z['wdl'][0]+.5*z['wdl'][1])/1000
    return clip(x)-clip(y),value(x)-value(y)

def analyze(rows,plan):
    assert len(rows)==plan['positions']==len({r['key'] for r in rows})
    assert len({r['eco'] for r in rows})==plan['games']
    assert len({r['fen'] for r in rows})==len(rows)
    rows=sorted(rows,key=lambda row:(row['id'],row['ply']))
    assert [r['id'] for r in rows]==[i for i in range(plan['games']) for _ in range(6)]
    sample=np.random.default_rng(plan['seed']).integers(plan['games'],size=(plan['bootstrap'],plan['games']))
    def interval(x):
        by_game=np.array(x,dtype=float).reshape(-1,6).mean(1)
        lo,hi=np.quantile(by_game[sample].mean(1),[.025,.975])
        return dict(mean=float(by_game.mean()),low=float(lo),high=float(hi))
    metrics={}
    for arm in 'BCT':
        jobs=[r['choices'][arm] for r in rows]
        times=np.array([x['ns']*1e-6 for x in jobs])
        nodes=[x['info']['stats']['nodes'] for x in jobs]
        depths=[x['depth'] for x in jobs]
        timed=[x['ns']*1e-6 for x in jobs if x['info']['stats']['stop']]
        assert len(timed)>=len(rows)*.8
        metrics[arm]=dict(nps=round(sum(nodes)*1000/times.sum()),mean_depth=float(np.mean(depths)),
            median_depth=float(np.median(depths)),median_ms=float(np.median(timed)),
            p95_ms=float(np.percentile(timed,95)),max_ms=float(max(times)),early_stops=len(jobs)-len(timed),
            total_nodes=int(sum(nodes)),partial=sum(x['info']['partial_iteration_used'] for x in jobs))
    cap_hits=sum(all(row['choices'][a]['info']['stats']['stop'] for a in ARMS) for row in rows)
    comparisons={}
    for c,r in ('CB','CT','TB'):
        effects=np.array([grade_delta(row,c,r) for row in rows])
        change=effects[:,0]
        depth=[row['choices'][c]['depth']-row['choices'][r]['depth'] for row in rows]
        comparisons[c+'-'+r]=dict(cp=interval(change),expected_score=interval(effects[:,1]),
            depth=interval(depth),nps_pct=100*(metrics[c]['nps']/metrics[r]['nps']-1),
            different=sum(row['choices'][c]['move']!=row['choices'][r]['move'] for row in rows),
            better=int(sum(change>0)),tied=int(sum(change==0)),worse=int(sum(change<0)),
            gain70=int(sum(change>=70)),loss70=int(sum(change<=-70)),
            halves=[float(change.reshape(-1,6)[k::2].mean()) for k in range(2)],
            by_pieces={label:float(change[mask].mean()) if any(mask) else None for label,mask in
                [('9-20',[x['pieces']<=20 for x in rows]),('21-32',[x['pieces']>=21 for x in rows])]})
    return dict(positions=len(rows),games=plan['games'],both_hit_cap=cap_hits,
        graded_positions=sum(bool(row['grades']) for row in rows),models=MODELS,metrics=metrics,contrasts=comparisons)

def summarize(plan,out=OUT):
    data=[]
    lanes=[]
    for cpu in CPUS:
        lane,records=verify(cpu,plan,out)
        assert lane==read(out/f'cpu{cpu}/verification.json')
        lanes.append(lane)
        data.extend(records)
    result=analyze(data,plan)
    result.update(lanes=lanes,plan=sha(out/'plan.json'))
    with (out/'decisions.csv').open('w',newline='') as stream:
        writer=csv.writer(stream)
        writer.writerow('key eco cpu ply pieces fen order cap model move depth nodes elapsed_ms sage_cp sf_cp sf_depth sf_nodes'.split())
        for row in sorted(data,key=lambda r:(r['id'],r['ply'])):
            for a in 'BCT':
                x=row['choices'][a]
                sf=row['grades'].get(x['move'],{})
                writer.writerow([row[k] for k in ['key','eco','cpu','ply','pieces','fen','order','cap']]+
                    [a,x['move'],x['depth'],x['info']['stats']['nodes'],x['ns']/1e6,x['cp'],
                     sf.get('cp',''),sf.get('depth',''),sf.get('nodes','')])
    lines=['Sage 512. Equal node budgets', '',
        f"{result['positions']} positions, {result['games']} games, {result['graded_positions']} disagreements graded.",
        f"Both reached the node limit on {result['both_hit_cap']} positions. Early mates allowed.",
        '', 'Model                         Nodes/s   Mean depth   Median timed ms']
    for a,v in result['metrics'].items():
        lines.append(f"{a} {MODELS[a]:26} {v['nps']:8,}   {v['mean_depth']:9.2f}   {v['median_ms']:12.2f}")
    lines+=['','First model minus second. Positive cp favours the first model.']
    for name,v in result['contrasts'].items():
        cp=v['cp']
        lines+=[f"{name}   speed {v['nps_pct']:+.1f}%   depth {v['depth']['mean']:+.2f} plies",
                f"      move quality {cp['mean']:+.2f} cp per position (95% interval {cp['low']:+.2f} to {cp['high']:+.2f})",
                f"      better / tied / worse  {v['better']} / {v['tied']} / {v['worse']}"]
    lines+=['','C-B compares equal node limits. C-T measures the effect of changing the joint search budget.',
            'Intervals resample whole games. Agreements contribute zero relative difference.',
            'T is the archived two-second joint search. B replays the original conventional search.',
            'Match Elo remains unknown.']
    (out/'Report.txt').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    return result

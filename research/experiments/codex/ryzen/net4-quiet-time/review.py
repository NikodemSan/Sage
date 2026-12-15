"""Opening-level paired comparisons, two repeats. Preserve all time-flagged cases."""
from grade import *
from bench import checked
import statistics as st,collections,random,math
def q(a,p):
    a=sorted(a)
    return a[math.ceil(len(a)*p)-1]
def timing(rows):
    out={}
    for arm in ARMS:
        vals=[r[arm] for r in rows.values()]
        wall=[x['wall_ms'] for x in vals];depth=[x['depth'] for x in vals]
        out[arm]=dict(wall_median=st.median(wall),wall_max=max(wall),wall_p99=q(wall,.99),mean_depth=st.mean(depth),
            mean_nodes=st.mean(v['nodes'] for v in vals),partial=sum(v['partial'] for v in vals),
            cpu_median=st.median(x['cpu_ms']/x['wall_ms'] for x in vals),
            stopped=sum(x['stopped'] for x in vals),moves=len(vals),
            repeat_changes=sum(rows[i,0][arm]['move']!=rows[i,1][arm]['move'] for i in range(144)))
    out['flagged']=sorted({i for (i,r),v in rows.items() if any(z['cpu_ms']/z['wall_ms']<.9 or abs(z['wall_ms']-1500)>30 for z in v.values())})
    out['node_pct']=100*(out['candidate']['mean_nodes']/out['pin']['mean_nodes']-1)
    out['depth_delta']=out['candidate']['mean_depth']-out['pin']['mean_depth']
    out['depth_counts']=dict(collections.Counter('lower' if v['candidate']['depth']<v['pin']['depth'] else 'equal' if v['candidate']['depth']==v['pin']['depth'] else 'higher' for v in rows.values()))
    out['by_cpu']={str(cpu):{arm:round(st.median(r[arm]['cpu_ms']/r[arm]['wall_ms'] for (i,rep),r in rows.items() if i%6==j),4) for arm in ARMS} for j,cpu in enumerate(CPUS)}
    return out
def clipped(x):return min(100,max(-100,x))
def classify(d):
    return int(min(d)>=40)-int(max(d)<=-40)
def metrics(rows):
    if not rows:return None
    return dict(n=len(rows),changed=sum(t['different'] for t in rows),
        improved=sum(t['sign']==1 for t in rows),worse=sum(t['sign']==-1 for t in rows),
        net=sum(t['sign'] for t in rows),clipped_mean=[st.mean(clipped(t['delta'][d]) for t in rows) for d in range(2)],
        raw_mean=[st.mean(t['delta'][d] for t in rows) for d in range(2)])
def interval(part,group):
    rng=random.Random(160013)
    groups=collections.defaultdict(list)
    for r in part:groups[r[group]].append(r)
    clumps=[(len(rr),sum(r['sign'] for r in rr),sum(sum(clipped(v) for v in r['delta'])/2 for r in rr)) for rr in groups.values()]
    a=[];b=[]
    for _ in range(20000):
        draw=rng.choices(clumps,k=len(clumps))
        n,g,c=map(sum,zip(*draw))
        a.append(g*100/n);b.append(c/n)
    return dict(groups=len(groups),net_percent=[q(a,.025),q(a,.975)],clipped_mean_cp=[q(b,.025),q(b,.975)])
def run():
    checked()
    rows,inputs=pairs();p=read('plan.json');cases=read('timed-cases.json')
    assert all(sha(ROOT/f)==k for f,k in p['scripts'].items())
    times=timing(rows)
    print('timing',times)
    if len(sys.argv)>1:return
    jobs=read('jobs.json')
    assert inputs==jobs['batches'] and jobs['plan']==sha(ROOT/'plan.json')
    assert len({c['eco'] for c in cases})==144
    records=[];grades={}
    for i,c in enumerate(cases):
        b=chess.Board()
        for fen,m in zip(c['prefix'],c['moves'],strict=True):
            assert b.fen()==fen
            b.push_uci(m)
        assert b.fen()==c['fen']
        need=any(rows[i,r]['pin']['move']!=rows[i,r]['candidate']['move'] for r in range(2))
        if need:
            name=f'raw/grade-{i}.json'
            v=read(name)
            assert v['plan']==sha(ROOT/'jobs.json') and v['game']==c['game'] and v['index']==i
            grades[name]=sha(ROOT/name)
            for key,obj in [('ref',v['ref']),*v['scores'].items()]:
                assert set(obj)=={'20','22'}
                for grade in obj.values():
                    board=b.copy()
                    assert key=='ref' or key==grade['pv'][0]
                    for m in grade['pv']:board.push_uci(m)
        for rep in range(2):
            pair=rows[i,rep];a,z=[pair[arm]['move'] for arm in ARMS]
            assert all(chess.Move.from_uci(m) in b.legal_moves for m in [a,z])
            diff=a!=z
            delta=[v['scores'][z][d]['cp']-v['scores'][a][d]['cp'] for d in ['20','22']] if diff else [0,0]
            ref=v['ref']['22']['pv'][0] if need else None
            records.append(dict(index=i,game=c['game'],eco=c['eco'],family=c['opening'],turn=b.fullmove_number,
                repeat=rep,flagged=i in times['flagged'],pin=a,candidate=z,ref=ref,different=diff,
                pin_san=b.san(chess.Move.from_uci(a)),candidate_san=b.san(chess.Move.from_uci(z)),
                delta=delta,sign=classify(delta),depths=[pair[j]['depth'] for j in ARMS]))
    by_rep=[metrics([r for r in records if r['repeat']==rep]) for rep in range(2)]
    total=metrics(records)
    clean=metrics([r for r in records if not r['flagged']])
    consistent=[(a,b) for a,b in zip(records[::2],records[1::2]) if a['pin']==b['pin'] and a['candidate']==b['candidate']]
    stable=metrics([a for a,b in consistent])
    gates=dict(net_openings=total['net']/2>=3,repeats=all(t['net']>0 for t in by_rep),
        mean=min(total['clipped_mean'])>0,cpu_balance=abs(times['candidate']['cpu_median']-times['pin']['cpu_median'])<=.02,
        flags=len(times['flagged'])<=14,clean=bool(clean and clean['net']>0))
    overall=dict(plan=sha(ROOT/'plan.json'),jobs=sha(ROOT/'jobs.json'),script=sha(ROOT/'review.py'),grades=grades,
        timing=times,primary=total,repeat=by_rep,clean=clean,stable=stable,
        eligible_for_further_test=all(gates.values()),gates=gates,
        by_eco=interval(records,'eco'),by_family=interval(records,'family'),
        ref_matches_among_changes={arm:sum(r['different'] and r[arm]==r['ref'] for r in records) for arm in ARMS},
        results=records)
    print({k:v for k,v in overall.items() if k not in ('timing','results','grades')})
    for r in records:
        if r['sign']:print(r['eco'],r['pin_san'],r['candidate_san'],r['delta'],r['depths'],r['flagged'])
    if (ROOT/'summary.json').exists():assert overall==read('summary.json')
    else:write('summary.json',overall)
if __name__=='__main__':run()


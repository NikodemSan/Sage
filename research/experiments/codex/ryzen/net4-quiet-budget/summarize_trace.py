"""Check replay provenance, exactness and grading. Report all arms, including regressions."""
from window import *
def summarize():
    co=read(ROOT/'cohort.json')
    cases=co['cases']
    p=read(ROOT/'plan.json')
    plan=read(ROOT/'replay-plan.json')
    assert co['plan']==sha(ROOT/'plan.json') and co['code']==sha(ROOT/'cohort.py')
    assert plan['cohort']==sha(ROOT/'cohort.json')
    rows=[]
    for j,c in enumerate(cases):
        record=read(path('replay',j))
        assert record['plan']==sha(ROOT/'replay-plan.json') and record['arm']==c['arm']
        assert j in plan['lanes'][record['lane']][c['arm']]
        r=record['result']
        logged=c['logged']['response']
        orig=r['ordinary']
        w=orig['watch']
        assert w['admitted']==0 and w['survive']<=w['displaced']<=w['total_lmp']
        def matches(log,m):
            return log['move']==m['move'] and log['score_cp']==m['score'] and log['depth']==m['depth'] and log['nodes']==m.get('nodes',m.get('info',{}).get('stats',{}).get('nodes'))
        valid=matches(logged,orig) and r['archive_exact'] and all(t['exact'] and matches(t['logged'],t['replay']) for t in r['prime'])
        arms={}
        for a,v in r['analyses'].items():
            delta=[record['grades'][d][v['move']]['cp']-record['grades'][d][orig['move']]['cp'] for d in ('20','22')]
            assert v['info']['stats']['nodes']<=logged['nodes']+1
            assert v['watch']['admitted']==0 or a=='quiet_count'
            arms[a]=dict(move=v['move'],delta=delta,depth=v['depth']-orig['depth'],nodes=v['info']['stats']['nodes'],
                        gain=min(delta)>=40,loss=max(delta)<=-40,changed=v['move']!=orig['move'],partial=v['info'].get('partial_iteration_used',False))
        qc=r['analyses']['quiet_count']['watch']
        row=dict(index=j,group=c['group'],control=c['control'],opening=c['opening'],id=c['id'],arm=c['arm'],played=c['played'],
             preferred=c['preferred'],reply=c['reply'],quiet_reply=c['quiet_reply'],quiet_best=c['quiet_best'],gap=c['gap'],
             valid=valid,exact_root=r['archive_exact'],prior=len(r['prime']),bad_prior=sum(not x['exact'] for x in r['prime']),
             original_depth=orig['depth'],nodes=logged['nodes'],watch=w,admitted=qc['admitted'],raised=qc['raised'],cutoffs=qc['cutoff'],arms=arms)
        rows.append(row)
        print(j,c['opening'],valid,w['reply_lmp'],w['reply_displaced'],w['reply_survive'],w['reduction'],w['full_depth'],w['alt_red'],w['alt_full'],[(a,v['move'],v['delta'],v['depth']) for a,v in arms.items() if v['changed']])
    valid=[r for r in rows if r['valid']]
    summary={}
    for name,part in [('all',valid),('mistakes',[r for r in valid if not r['control']]),('controls',[r for r in valid if r['control']]),('v9',[r for r in valid if r['group']=='v9'])]:
        agg={k:sum(r['watch'][k] for r in part) for k in ('total_lmp','displaced','first_quiet','survive','first_survive','reply_lmp','reply_displaced','reply_survive')}
        agg.update({k:sum(r[k] for r in part) for k in ('admitted','raised','cutoffs','nodes','prior')})
        for arm in plan['arms']:
            variants=[r['arms'][arm] for r in part if arm in r['arms']]
            agg[arm]=dict(total=len(variants),changed=sum(v['changed'] for v in variants),gains=sum(v['gain'] for v in variants),
                losses=sum(v['loss'] for v in variants),lower_depth=sum(v['depth']<0 for v in variants),partial=sum(v['partial'] for v in variants))
        summary[name]=agg
        print(name,agg)
    write(ROOT/'trace-summary.json',dict(plan=sha(ROOT/'replay-plan.json'),code=sha(Path(__file__)),rows=rows,summary=summary))
if __name__=='__main__':summarize()

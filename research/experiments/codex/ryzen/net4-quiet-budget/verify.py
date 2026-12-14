"""Validate derived claims and the relationship of raw records to frozen plans."""
from window import *
def check():
    co=read(ROOT/'cohort.json')
    p=read(ROOT/'plan.json')
    assert p['oracle']==sha(STOCKFISH) and p['phase']==sha(PHASE)
    assert p['code']==sha(ROOT/'window.py') and p['reader']==sha(Path(scout.prior.__file__)) and p['scout']==sha(Path(scout.__file__))
    assert co['plan']==sha(ROOT/'plan.json')
    tables=games()
    assert len(p['samples'])==len(set(s['id'] for s in p['samples']))==118
    for s in p['samples']:
        r=s['row'];g=tables[r['archive']][r['round']]
        for key in s['tasks']:
            t=p['tasks'][key];idx=len(t['prefix'])
            assert t['start']==g['fen'] and t['prefix']==[z['response']['move'] for z in g['moves'][:idx]]
            assert g['moves'][idx]['request']['fen']==t['fen'] and g['moves'][idx]['response']['move']==t['played']
    screen=collect('screen')
    assert set(screen)==set(p['tasks'])
    assert nominate(p,screen)==read(ROOT/'selected.json')
    assert set(collect('grade'))==set(read(ROOT/'selected.json'))
    phases=read(ROOT/'phase-check.json')
    assert phases['boundaries']==sha(ROOT/'boundaries.json') and phases['cohort']==sha(ROOT/'cohort.json')
    assert all(read(path('boundary',i))['boundary']==phases['boundaries'] for i in range(6))
    raw=collect('boundary')
    for s in p['samples']:
        r=s['row'];d=phases['rows'][s['id']]
        for label,key in read(ROOT/'boundaries.json')['links'][s['id']].items():
            assert [raw[key][x]['white']*(1 if r['sage_white'] else -1) for x in ('20','22')]==d[label]
    a=read(ROOT/'isolate-plan.json')
    assert a['trace']==sha(ROOT/'trace-summary.json') and a['cohort']==sha(ROOT/'cohort.json')
    trace=read(ROOT/'trace-summary.json')
    assert len(trace['rows'])==19 and all(r['valid'] for r in trace['rows'])
    summary=[]
    for j,c in enumerate(co['cases']):
        logged=c['logged']['response'];f=read(path('replay',j))
        assert f['plan']==sha(ROOT/'replay-plan.json')
        fr=f['result']
        assert all(t['exact'] for t in fr['prime']) and fr['archive_exact']
        for k,v in fr['analyses'].items():
            for d in ('20','22'):
                assert f['grades'][d][v['move']]['cp']-f['grades'][d][c['played']]['cp']==trace['rows'][j]['arms'][k]['delta'][int(d)//2-10]
        if c['control']:continue
        x=read(path('isolate',j))
        assert x['plan']==sha(ROOT/'isolate-plan.json')
        res=x['result']
        assert res['ordinary']['watch']==fr['ordinary']['watch'] and res['prime']==fr['prime']
        assert res['archive_exact']
        v=res['analyses']
        for k in ('played','alternative'):
            assert v[k]['depth']==logged['depth'] and not v[k]['info']['stats']['stop']
        d=dict(index=j,opening=c['opening'],sage_forced_gap=v['alternative']['score']-v['played']['score'],sf_gap=c['gap'],at_depth={})
        if 'direct' in v:
            assert v['direct']['watch']['admitted']>0
            d['direct']=dict(move=v['direct']['move'],played=c['played'],admitted=v['direct']['watch']['admitted'],depth=v['direct']['depth'])
        for k in ('quiet_count','alternate_full'):
            t=trace['rows'][j]['arms'][k]
            if t['gain']:
                h=v[k] if t['depth']<0 else fr['analyses'][k]
                assert h['depth']==logged['depth'] and not h['info']['stats']['stop']
                assert all(not x['grades'][depth][h['move']]['bounded'] for depth in ('20','22'))
                d['at_depth'][k]=dict(move=h['move'],nodes=h['info']['stats']['nodes'],ratio=h['info']['stats']['nodes']/logged['nodes'],
                   delta=[x['grades'][depth][h['move']]['cp']-x['grades'][depth][c['played']]['cp'] for depth in ('20','22')])
        summary.append(d)
    scan=read(ROOT/'rescan-plan.json')
    assert scan['phase']==sha(ROOT/'phase-check.json') and scan['code']==sha(ROOT/'rescan.py')
    assert all(read(path('rescan',i))['rescan']==sha(ROOT/'rescan-plan.json') for i in range(6))
    rr=collect('rescan')
    assert sorted(rr)==scan['keys']
    later={}
    for game,keys in scan['windows'].items():
        detail=[]
        for key in keys:
            v=rr[key]
            if not v['flag']:continue
            task=p['tasks'][key]
            gaps=[v['preferred'][d]['cp']-v['actual'][d]['cp'] for d in ('20','22')]
            assert min(gaps)>=40 and gaps==v['gap']
            detail.append(dict(key=key,ply=task['ply'],move=task['ply']//2+1,played=task['played'],better=v['preferred']['22']['pv'][0],
                              gap=gaps,playable=v['playable']))
        later[game]=detail
    totals={k:dict(games=sum(any(test(v) for v in w) for w in later.values()),distinct=len({v['key'] for w in later.values() for v in w if test(v)})) for k,test in [('all',lambda v:True),('playable',lambda v:v['playable'])]}
    print(totals)
    for k,v in later.items():print(k,[(q['move'],q['played'],q['better'],q['gap'],q['playable']) for q in v])
    return dict(script=sha(Path(__file__)),isolate=sha(ROOT/'isolate-plan.json'),rescan=sha(ROOT/'rescan-plan.json'),sensitivity=summary,additional=later,additional_summary=totals)
if __name__=='__main__':
    result=check()
    dest=ROOT/'verified.json'
    if dest.exists():assert read(dest)==result
    else:write(dest,result)

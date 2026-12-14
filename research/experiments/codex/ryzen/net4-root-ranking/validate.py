"""Audit the saved packet offline, including legal moves and exact replay controls."""
from build import *
import chess,statistics
def identity(v,ref):
    assert (v['move'],v['score'],v['depth'],v['nodes'])==(ref['move'],ref['score_cp'],ref['depth'],ref['nodes'])
def legal(b,m):
    if m:assert chess.Move.from_uci(m) in b.legal_moves,(m,b.fen())
def audit():
    p=read(R/'plan.json');dp=read(R/'detail-plan.json')
    assert all(sha(R/k)==v for k,v in {**p['hashes'],**dp['scripts']}.items())
    assert read(R/'archive-plan.json')['script']==sha(R/'archive.py')
    assert read(R/'build.json')['generator']==sha(R/'build.py')
    assert read(R/'detail-build.json')['script']==sha(R/'detail_build.py')
    assert all(sha(R/dir/arm/n)==digest for dir,src in [('engines','build.json'),('detail','detail-build.json')] for arm,fs in read(R/src)['packages'].items() for n,digest in fs.items() if n.endswith('.py'))
    cases=read(R/'cases.json');rows=[];nchecks=0;maxima=[]
    for i in range(6):
        info=read(R/f'raw/prime-{i}.json')
        assert info['harness']==sha(R/'archive.py')
        maxima.append(max(max(z['counts'],default=0) for z in info['counts']))
    for k,c in cases.items():
        path=R/f'raw/{k}.json';v=read(path);w=read(R/f'raw/detail-{k}.json')
        assert v['id']==w['id']==k and v['plan']==sha(R/'plan.json') and w['plan']==sha(R/'detail-plan.json')
        assert sha(path)==dp['prior'][k] and v['weights']=='e828d392dd77208ca1d5da81e8dfead9183acd71e94d1537035eb12f53f865e6'
        case=c['case'];o=v['original']
        if k.startswith('g'):
            identity(o,case['logged']['response'])
            for z in v['prime']:
                assert z['exact'];identity(z['replay'],z['logged'])
            b=chess.Board(c['game']['fen'])
            for m,item in zip(case['prefix'],c['game']['moves'],strict=True):
                assert b.fen()==item['request']['fen'] and m==item['response']['move']
                b.push_uci(m)
            assert case['preferred']==w['move']
        else:
            assert c['prime']==v['prime'] and len(v['prime'])==3 and [{a:z[a] for a in c['known'][0]} for z in v['iterations']]==c['known']
            b=chess.Board()
            for f,m in zip(case['prefix'],case['moves'],strict=True):
                assert b.fen()==f
                b.push_uci(m)
        assert b.fen()==case['fen']
        last=v['trace'][-1]
        assert not last['stopped'] and last['depth']==o['depth'] and last['score']==o['score'] and last['alpha']<o['score']<last['beta']
        assert last['stages'][-1]['after']==o['nodes'] and o['move']==v['iterations'][-1]['move']
        for attempt in v['trace']:
            for x in attempt['stages']:
                legal(b,x['move']);legal(b,x['incumbent'])
                assert x['before']<x['after']
        for h in v['probes']:
            assert h['arms']['0']==last['stages'][h['index']]
            nchecks+=1
            for arm,a in h['arms'].items():
                assert a['move']==h['move'] and a['before']==h['arms']['0']['before']
                child=b.copy();child.push_uci(a['move']);legal(child,a['reply'])
        j=w['index'];x=w['arms'];base=x['0']['first']
        assert base==last['stages'][j] and w['move']==base['move']
        assert not any(a['move']==w['move'] for a in last['stages'][:j])
        for mode,a in x.items():
            y=a['first']
            assert y['before']==base['before'] and y['move']==base['move'] and y['alpha']==base['alpha']
            child=b.copy();child.push_uci(w['move'])
            legal(child,y['reply'])
            for z in a.get('line',[]):child.push_uci(z['move'])
            if mode in ('1','3','6','7','8','9'):assert y['actual']==base['full']
            if mode=='5':assert y['actual']==base['actual'] and y['lo']==base['lo'] and base['exit']==2
            if mode=='6':assert y['lo']==base['alpha'] and y['hi']==base['beta'] and not y['cut']
            if mode=='9':assert y==x['6']['first'] and a['tail'][0]==y and a['tail'][-1]['after']==a['nodes']
        rec=dict(id=k,opening=case['opening'],prior=len(v['prime']),move=o['move'],ref=w['move'],rank=base['rank'],red=base['red'],alpha=base['alpha'],tt=base['exit']==2,
            scores={m:z['first']['score'] for m,z in x.items()},nodes={m:z['first']['after']-base['before'] for m,z in x.items()},original=o['nodes'])
        if '9' in x:
            a=x['9'];legal(b,a['move'])
            rec.update(end=a['move'],accepted=a['complete'],cost=a['nodes']-o['nodes'],newscore=a['score'])
        if k.startswith('g'):
            assert len(v['probes'])==2
            played=next(z['arms'] for z in v['probes'] if z['move']==o['move'])
            rec.update(played_wide=played['3']['score'],alt_wide=x['3']['first']['score'],reply={})
            for name,arm in [('best',x['3']['first']),('played',played['3'])]:
                rec['reply'][name]=[case['grades'][d][name]['pv'][1] for d in ('20','22')]+[arm['reply']]
        rows.append(rec)
    g=[v for v in rows if v['id'].startswith('g')]
    stats=dict(prime=sum(v['prior'] for v in g),checks=nchecks,max_records=maxima,reduced=sum(v['red']>0 for v in g),tt=sum(v['tt'] for v in g),
        beat={m:[v['id'] for v in g if m in v['scores'] and v['scores'][m]>v['alpha']] for m in ['0','1','3','5','6','7','8']},
        wide_pair=[v['id'] for v in g if v['alt_wide']>v['played_wide']],
        agree={name:sum(v['reply'][name][1]==v['reply'][name][2] for v in g) for name in ['played','best']},
        extra=sum(v['cost'] for v in g),original=sum(v['original'] for v in g),
        wide_extra=sum(v['nodes']['3']-v['nodes']['0'] for v in g))
    print(stats)
    for v in g:print(v['id'],v['alpha'],v['scores'],v['end'],v['accepted'],v['cost'])
    output=dict(stats=stats,records=rows)
    if (R/'summary.json').exists():assert read(R/'summary.json')==output
    else:write(R/'summary.json',output)
if __name__=='__main__':audit()


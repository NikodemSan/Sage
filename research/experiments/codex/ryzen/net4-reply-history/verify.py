"""Offline consistency, prefix and scoring checks. No engine or weights needed."""
from analyze import *
from switches import events
from compare import jobs
from more import jobs as additional
def checklines(b,lines,m=None):
    assert set(lines)=={'20','22'}
    for z in lines.values():
        pos=b.copy()
        assert z['nodes']>0 and z['pv'] and (m is None or z['pv'][0]==m)
        for u in z['pv']:pos.push_uci(u)
def batch(b,scores,moves):
    assert sorted(scores)==sorted(moves)
    for m,lines in scores.items():checklines(b,lines,m)
def verify():
    cases={**read(W/'cases.json'),**read(W/'extra-cases.json')}
    assert len(cases)==62
    for n in ['make','extra','live','budget','reference','compare','more','switches']:
        p=read(W/(n+'.json'))
        assert sha(W/(n+'.py'))==p['script']
        if 'sf' in p:assert p['sf']==read(P/'reply-plan.json')['sf']
    a=read(W/'make.json');p=read(W/'plan.json');ex=read(W/'extra.json')
    assert a['parent']==sha(P/'build.json') and cols==a['cols']
    for arm,files in a['sources'].items():
        for n,h in files.items():
            if n.endswith('.py'):assert sha(W/'engines'/arm/n)==h
            else:assert h==read(P/'build.json')['packages'][arm][n]
    for d,files in [(W,p['files']),(P,p['parent']),(T/'raw',read(W/'switches.json')['inputs'])]:
        for n,h in files.items():assert sha(d/n)==h
    assert ex['data']==sha(W/'extra-cases.json') and ex['source']==sha(W/'collect.py') and ex['plan']==sha(W/'plan.json')
    rh=read(W/'reference.json');bu=read(W/'budget.json')
    assert bu['live']==sha(W/'live.py')
    assert jobs()==read(W/'compare.json')['jobs'] and additional()==read(W/'more.json')['jobs']
    profiles=summary();assert profiles==read(W/'profiles.json')
    expected=set()
    def raw(n,k,plan):
        path=W/f'raw/{n}-{k}.json';expected.add(path)
        r=read(path)
        assert r.get('key',k)==k and r['plan']==sha(W/(plan+'.json'))
        return r
    primed=Counter()
    for k,c in cases.items():
        v=c['case'];b=board(v);op=b.copy();op.push_uci(v['played'])
        t=raw('trace',k,'plan')
        its=t['iterations'];end=its[-1];primed[k[0]]+=len(t['prime'])
        assert end['move']==v['played']
        if k.startswith('g'):
            assert all(row['exact'] for row in t['prime'])
            assert all(v['logged']['response'][q]==val for q,val in end.items()),k
        else:assert its==c['known'] and len(t['prime'])==3
        assert its==[dict(move=r['best'],score_cp=r['score'],nodes=r['nodes'],depth=r['depth']) for r in t['calls'] if r['accepted']]
        for r in t['calls']:
            assert r['accepted']==bool(not r['stop'] and r['lo']<r['score']<r['hi'])
            for row in r['rows']:
                assert len(row)==len(cols) and r['stages'][str(row[0])]['move']==v['played']
                assert op.is_legal(chess.Move.from_uci(row[1]))
        if k in rh['pairs'] or k in rh['controls']:
            chk=raw('check',k,'reference')
            if k in rh['pairs']:
                ref,act=rh['pairs'][k]
                assert ref==targets(k,c) and act==last(k)
                z=chk['reply'];batch(op,z,[ref,act])
                assert chk['gap']==[z[ref][d]['cp']-z[act][d]['cp'] for d in ['20','22']]
            if k in rh['controls']:
                checklines(b,chk['free'])
                z=chk['forced'];batch(b,z,{v['played']}|{s['pv'][0] for s in chk['free'].values()})
                assert chk['regret']==[max(r[d]['cp'] for r in z.values())-z[v['played']][d]['cp'] for d in ['20','22']]
                assert max(chk['regret'])<=20
        for n in ['compare','more']:
            j=read(W/(n+'.json'))['jobs']
            if k in j:batch(b,raw(n,k,n)['scores'],j[k])
        r=raw('live',k,'live')['results']
        base=r['base']
        assert base['move']==end['move'] and base['nodes']==end['nodes']
        assert [{q:y[q] for q in end} for y in base['calls']]==its
        more=raw('budget',k,'budget')['results'] if k in bu['arms'] else {}
        assert sorted(more)==sorted(bu['arms'].get(k,[]))
        for name in policies:
            x=r[name]
            assert bool(x.get('inactive'))==all(name not in y['nominees'] for y in base['calls'][:-1])
            if x.get('inactive'):continue
            assert x['nodes']<=end['nodes']+1
            assert (name in more)==(not x['stop'] and x['nodes']<end['nodes'])
            if name in more:
                y=more[name]
                assert y['stop'] and y['nodes']==end['nodes']+1
                assert x['calls']==y['calls'][:len(x['calls'])] and x['used']==y['used'][:len(x['used'])]
                x=y
            assert x['calls'] and x['used'] and b.is_legal(chess.Move.from_uci(x['move']))
            first=x['used'][0]['d']-1
            assert all(all(x['calls'][j][q]==its[j][q] for q in end) for j in range(first))
            for u in x['used']:
                prev=x['calls'][u['d']-2]
                assert u['d']>=12 and prev['move']==u['root'] and prev['nominees'][name]==u['want']
                assert all(i[1]==1 for i in u['searched'])
    sw=read(W/'switches.json')
    for k,j in sw['jobs'].items():batch(board(j['case']),raw('switch',k,'switches')['scores'],j['moves'])
    assert len(sw['records'])==316
    for k,r in sw['records'].items():
        if k.startswith('g'):assert r['events']==events(read(W/f'raw/trace-{k}.json')['iterations'])
    assert primed==dict(g=384,t=102)
    assert expected==set((W/'raw').glob('*.json'))
    assert analyze()==read(W/'results.json') and analyze(True)==read(W/'extended.json')
    from contrast import contrast
    assert dict(capped=contrast(False),extended=contrast(True))==read(W/'contrast.json')
    print('Verified',len(cases),'cases,',sum(primed.values()),'priming searches,',len(expected),'raw files, grades and both summaries.')
if __name__=='__main__':verify()


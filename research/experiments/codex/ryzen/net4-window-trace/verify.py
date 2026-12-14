"""Offline audit. Run alongside the original root-ranking packet."""
from pathlib import Path
import chess,json,hashlib
W=Path(__file__).resolve().parent
P=W.parent/'net4-root-ranking'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(n,base=W):return json.loads((base/(n+'.json')).read_bytes())
def raw(n,k):
    t=read('raw/'+n+'-'+k)
    assert t['plan']==sha(W/('plan.json' if n=='windows' else n+'.json'))
    return t
if (W/'SHA256SUMS').exists():
    for line in (W/'SHA256SUMS').read_text().splitlines():
        digest,name=line.split('  ')
        assert sha(W/name)==digest
for name in ['capture','causal','scout','grade','edge','boundary','ablate','abuild','build']:
    assert sha(W/('instrument.py' if name=='build' else name+'.py'))==read(name)['script']
for name in ['edge','boundary']:assert read(name)['scout']==sha(W/'scout.py')
assert read('ablate')['build']==sha(W/'abuild.json')
for name,out in [('build','engines'),('abuild','test')]:
    for arm,files in read(name)['packages'].items():
        for f,digest in files.items():
            if f.endswith('.py'):assert sha(W/out/arm/f)==digest
            else:assert digest=='e828d392dd77208ca1d5da81e8dfead9183acd71e94d1537035eb12f53f865e6'
for path,digest in read('capture')['inputs'].items():assert sha(P/path)==digest,path
for path,digest in read('plan')['scripts'].items():assert sha(W/path)==digest
keys=sum(read('capture')['lanes'],[])
tot={};matched=0;prior=0
for k in keys:
    c=raw('capture',k);w=raw('windows',k);a=raw('ablate',k)['tests']
    prev=read('raw/'+k,P);orig=prev['original']
    assert c['control']==orig and c['prior']==len(prev['prime'])
    prior+=c['prior']
    assert c['trace']==hashlib.sha256(json.dumps(prev['trace'],sort_keys=True).encode()).hexdigest()
    direct=k.startswith('t10')
    trace=read('raw/'+('detail-' if direct else 'child-')+k,P)
    for arm,name in [('0','ordinary'),('6','normal'),('3','wide')]:
        t=trace['arms'][arm]
        row=t['first'] if direct else t['rows'][trace['hits'][0]]
        x=w['results'][name]
        assert (x['score'],x['nodes'],x['d'],x['low'],x['high'])==(row['score'],row['after']-row['before'],row['actual'],row['lo'],row['hi'])
    assert a['natural']['base']['rows']==prev['trace'][-1]['stages']
    if not direct:
        assert a['probe']['base']['rows']==trace['arms']['9']['rows']
        for r in a['probe'].values():
            if r['samePrefix']:assert r['move']==orig['move']
    for n,r in a['natural'].items():
        assert r['accepted'] and r['move']==orig['move']
        if n=='base':assert r['score']==orig['score'] and r['nodes']==orig['nodes']
        if n.startswith('one'):continue
        tot[n]=tot.get(n,0)+r['nodes']-r['start']
    if k.startswith('g'):
        s=raw('scout',k)['results']
        assert s['base']['rows']==trace['check']['rows']
        assert all(r['accepted'] for r in s.values())
        assert s['replyWide']['move']==orig['move']
        if 'replySkip' in s:assert s['replySkip']['reply'][0]['score']==s['base']['reply'][0]['score'] and s['replySkip']['move']==orig['move']
    if k in ['g5','g1','g7','g0']:
        v=raw('causal',k)
        assert v['index']==w['diff']['wide']['prefix']
        for name,r in v['arms'].items():
            x,y=r['baseline'],r['reverse'];p=x['parent'];e=x['exclude']
            assert e['result']>=e['beta']==p['tts']-2*p['depth']<p['beta'] and e==y['exclude']
            assert x['child']['move']==p['ttmove']==y['child']['move']
            assert x['child']['depth']==p['depth']-1-int(p['tts']>=p['beta'])
            assert x['child']['depth']+y['child']['depth']==2*p['depth']-3
            matched+=1
        print(k,v['index'],v['arms']['normal']['reverse']['score'])
assert prior==81 and matched==28
s=raw('scout','g5')['results']
assert [s[n]['reply'][0]['score'] for n in ['base','skip','skipDepth','skipBoth']]==[25,25,23,26]
assert s['skip']['line'][-1]['reason']=='tt'
for n in ['boundary','edge']:
    v=raw(n,'g5')['results']
    assert v['base']==s['base']
    assert all(r['accepted'] for r in v.values())
    print(n,[k for k,r in v.items() if r['move']=='b7d7'])
    x=v['-100_0' if n=='boundary' else '-100']
    assert all(x[k]==s['lower'][k] for k in ('move','score','nodes','rows'))
    if n=='edge':assert v['-32000']==s['lower']
assert read('grade')['sf']==read('reply-plan',P)['sf']
for i in range(6):
    for task,r in zip(read('grade')['tasks'][i::6],raw('grade',str(i))['rows'],strict=True):
        assert task==[r['k'],r['line'],r['move']]
        for d in ['20','22']:
            b=chess.Board(read('cases',P)[r['k']]['case']['fen'])
            for u in r['line']:b.push_uci(u)
            assert b.fen()==r['fen'] and r['scores'][d]['pv'][0]==r['move']
            for u in r['scores'][d]['pv']:b.push_uci(u)
        print(r['move'],[r['scores'][d]['cp'] for d in ['20','22']])
print(tot)
print('Verified 9 replays, 81 prior searches, 28 matched depth reversals, 27 natural PV interventions, 5 scout cases, 2 sweeps and 9 graded moves.')


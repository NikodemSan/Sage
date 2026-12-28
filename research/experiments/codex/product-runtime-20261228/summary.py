"""Check the locked inputs, replay exact comparisons and implement the protocol."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from build import R,CPUS,ARMS,LIVE,OLD,sha,read,persist
import statistics,math,random

def analyse(control,trial,lock,original):
    path=R/f'timing-{control}-{trial}.json'
    data=read(path)
    assert data['lock']==lock and (data['control'],data['trial'])==(control,trial)
    rows=data['rows']
    assert [r['slot'] for r in rows]==list(range(328))
    for i,pair in enumerate(data['workers']):
        assert [a['arm'] for a in pair]==[control,trial]
        assert all(a['lane']['cpu']==CPUS[i] for a in pair)
    assert len(data['workers'])==6
    for n,r in enumerate(rows):
        assert r[control]['result']==r[trial]['result']==original[n]['base']['result']
        assert r['cpu']==CPUS[n%6] and r['first']==(control,trial)[(n%6+n//6)%2]
        assert r[control]['wall_ns']>0 and r[trial]['wall_ns']>0
    def factors(sub):return [math.log(r[control]['wall_ns']/r[trial]['wall_ns']) for r in sub]
    def stats(sub):
        nodes=sum(r[control]['result']['nodes'] for r in sub)
        it=sum(len(r[control]['result']['iterations']) for r in sub)
        def total(a,k):return sum(r[a][k] for r in sub)
        return dict(n=len(sub),nodes=nodes,iterations=it,paired=math.exp(statistics.mean(factors(sub))),
            aggregate=total(control,'wall_ns')/total(trial,'wall_ns'),
            cpu=total(control,'cpu_ns')/total(trial,'cpu_ns'),
            nps={a:nodes*1e9/total(a,'wall_ns') for a in (control,trial)},
            wins=sum(r[control]['wall_ns']>r[trial]['wall_ns'] for r in sub))
    allrows=stats(rows)
    assert allrows['nodes']==42072194 and allrows['iterations']==4592
    split={a:stats([r for r in rows if r['first']==a]) for a in (control,trial)}
    lanes={str(cpu):stats([r for r in rows if r['cpu']==cpu]) for cpu in CPUS}
    rng=random.Random(28122662)
    f=factors(rows)
    b=sorted(math.exp(sum(rng.choices(f,k=len(f)))/len(f)) for _ in range(20000))
    print(control,trial,allrows,[b[499],b[19499]])
    return dict(all=allrows,interval=[b[499],b[19499]],splits=split,lanes=lanes,timing=sha(path))

def run(fallback):
    spec=read(R/'inputs.json')
    assert all(sha(R/n)==v for n,v in spec['scripts'].items())
    assert sha(LIVE/'timing1.json')==spec['previous']==OLD
    original=read(LIVE/'timing1.json')['rows']
    lock=sha(R/'inputs.json')
    proof={}
    for a in ARMS:
        p=R/f'cold-{a}-12.json'
        proof[p.name]=sha(p)
        d=read(p)
        assert d['input']==lock and d['check']==['e2e4',41,10,14973]
        assert d['consecutive']==read(R/'cold-base-12.json')['consecutive']
        assert all(d['files'][n]==h for n,h in spec['engines'][a].items())
        assert d['under_30_s'] and max(d['memory'].values())<2e9 and d['runtime_bytes']<5e7
    for a in ('base','trial'):
        p=R/f'oracle-{a}-12.json'
        proof[p.name]=sha(p)
        d=read(p)
        assert d['lock']==lock and d['data']==read(R/'oracle-base-12.json')['data']
    if fallback:
        assert not read(R/'combined.json')['eligible']
        proof['combined.json']=sha(R/'combined.json')
    arm='frame' if fallback else 'trial'
    results={a:analyse(a,arm,lock,original) for a in (['base'] if fallback else ['base','frame','packed'])}
    whole=results['base']['all']
    ok=min(whole['paired'],whole['cpu'])>=(1.12 if fallback else 1.18)
    ok &= results['base']['interval'][0]>(1.08 if fallback else 1.12)
    if not fallback:ok &= min(results[a]['all']['paired'] for a in ('frame','packed'))>1.02
    persist(R/('fallback.json' if fallback else 'combined.json'),dict(lock=lock,checks=proof,
        results=results,arm=arm,eligible=ok))
    print('Eligible for direct games',arm,ok)

if __name__=='__main__':
    assert __debug__ and sys.argv[1:] in ([],['fallback'])
    run(bool(sys.argv[1:]))

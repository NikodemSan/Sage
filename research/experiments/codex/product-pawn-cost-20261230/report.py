"""Paired comparisons and compile budget. All decisions use identical fixed work."""
from pathlib import Path
import math,statistics,subprocess,sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from build import R,read,persist,ARMS,CPUS,verify,sha,LIVE,OLD,build

PAIRS=[('contact','late'),('contact','both'),('contact','joined'),('late','joined'),('both','joined')]

def inspect():
    rec=read(R/'inputs.json')
    lock=verify(ARMS)
    candidates={}
    common=read(R/'cold-base-12.json')
    for name in ARMS:
        cold=read(R/f'cold-{name}-12.json')
        assert cold['files']==rec['engines'][name] and cold['input']==lock and cold['script']==sha(R/'cold.py')
        assert cold['consecutive']==common['consecutive'] and cold['environment']==common['environment']
        assert cold['check']==['e2e4',41,10,14973] and 0<cold['seconds']
        assert cold['runtime_bytes']<50_000_000 and max(cold['memory'].values())<2_000_000_000
        if name!='base':
            oracle=read(R/f'oracle-{name}-12.json')
            assert oracle['lock']==lock and oracle['data']==read(R/'oracle-contact-12.json')['data']
            assert oracle['data']['count']['positions']==11829
        candidates[name]={'seconds':cold['seconds'],'fits':cold['seconds']<30}
    return candidates

def compare(a,b,previous,lock):
    path=R/f'timing-{a}-{b}.json'
    raw=read(path)
    rows=raw['rows']
    assert raw['lock']==lock and raw['trial']==b and raw['control']==a
    assert len(raw['workers'])==6
    env=read(R/'cold-base-12.json')['environment']
    for cpu,pair in zip(CPUS,raw['workers'],strict=True):
        assert [x['arm'] for x in pair]==[a,b]
        assert all(x['lane']['cpu']==cpu and x['versions']==env for x in pair)
    assert [x['slot'] for x in rows]==list(range(328))
    for j,x in enumerate(rows):
        assert x[a]['result']==previous[j]==x[b]['result']
        assert x['cpu']==CPUS[j%6] and x['first']==(a,b)[(j%6+j//6)%2]
        assert previous[j]['depth']==14 or abs(previous[j]['score_cp'])>29000
        assert not previous[j]['partial'] and not previous[j]['stats']['stop']
    def stats(data):
        def totals(arm):
            return dict(nodes=sum(x[arm]['result']['nodes'] for x in data),
                  wall=sum(x[arm]['wall_ns'] for x in data)/1e9,cpu=sum(x[arm]['cpu_ns'] for x in data)/1e9)
        c,d=totals(a),totals(b)
        assert c['nodes']==d['nodes']
        logs=[math.log(x[a]['wall_ns']/x[b]['wall_ns']) for x in data]
        return dict(n=len(data),control=c,trial=d,wall=c['wall']/d['wall'],cpu=c['cpu']/d['cpu'],
                    paired=math.exp(statistics.mean(logs)))
    overall=stats(rows)
    assert overall['control']['nodes']==42072194
    return dict(all=overall,first={k:stats([x for x in rows if x['first']==k]) for k in (a,b)},sha=sha(path))

def report(run):
    def call(*args):subprocess.run([sys.executable,'-B','-u',*args],check=True,cwd=R)
    if run:
        if not (R/'inputs.json').exists():print('Lock',build('trial'),flush=True)
        for name in ARMS:
            if not (R/f'cold-{name}-12.json').exists():call('cold.py',name)
            if name!='base' and not (R/f'oracle-{name}-12.json').exists():call('oracle.py',name)
    lock=verify()
    assert sha(LIVE/'timing1.json')==OLD
    prev=[x['base']['result'] for x in read(LIVE/'timing1.json')['rows']]
    cold=inspect()
    readings={}
    def measure(a,b):
        if run and not (R/f'timing-{a}-{b}.json').exists():call('timing.py',a,b)
        rec=compare(a,b,prev,lock)
        readings[a+'-'+b]=rec
        print(a,b,[round(rec['all'][key],5) for key in ['paired','cpu','wall']],flush=True)
    for a,b in PAIRS:measure(a,b)
    def floor(a,b):
        rec=readings[a+'-'+b]['all']
        return min(rec['paired'],rec['cpu'])
    qualified=['contact'] if cold['contact']['fits'] else []
    for tag in ('late','both','joined'):
        if not cold[tag]['fits']:continue
        speed=floor('contact',tag)
        if tag=='late' and speed>=1.02:qualified.append(tag)
        if tag=='both' and speed>=.99 and cold['contact']['seconds']-cold[tag]['seconds']>=2:qualified.append(tag)
        if tag=='joined' and speed>=1.02 and min(floor(k,tag) for k in ['late','both'])>=.99:
            qualified.append(tag)
    if not qualified:
        persist(R/'report.json',dict(lock=lock,cost=cold,comparisons=readings,qualified=[],chosen=None))
        return
    values={k:1. if k=='contact' else floor('contact',k) for k in qualified}
    close=[k for k in qualified if values[k]>=max(values.values())*.99]
    chosen=min(close,key=lambda k:cold[k]['seconds'])
    measure('base',chosen)
    # Keep the prior direct cost decision separate from the safety checks on actual fit.
    valid=floor('base',chosen)>=.93
    record=dict(lock=lock,cost=cold,comparisons=readings,qualified=qualified,values=values,close=close,
                selected=chosen,chosen=chosen if valid else None)
    persist(R/'report.json',record)
    print(chosen,valid,flush=True)

if __name__=='__main__':
    assert __debug__ and sys.argv[1:] in (['run'],['verify'])
    report(sys.argv[1]=='run')

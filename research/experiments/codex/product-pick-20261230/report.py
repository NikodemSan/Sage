"""Paired comparisons and compile budget. All decisions use identical fixed work."""
from pathlib import Path
import math,statistics,subprocess,sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from build import R,read,persist,ARMS,CPUS,verify,sha,LIVE,OLD,build

from build import STAGES

def inspect(name):
    rec=read(R/'inputs.json')
    lock=verify([name])
    common=read(R/'cold-base-12.json')
    cold=read(R/f'cold-{name}-12.json')
    assert cold['files']==rec['engines'][name] and cold['input']==lock and cold['script']==sha(R/'cold.py')
    assert cold['consecutive']==common['consecutive'] and cold['environment']==common['environment']
    assert cold['check']==['e2e4',41,10,14973] and 0<cold['seconds']
    assert cold['runtime_bytes']<50_000_000 and max(cold['memory'].values())<2_000_000_000
    oracle=read(R/f'oracle-{name}-12.json')
    assert oracle['lock']==lock and oracle['data']==read(R/'oracle-base-12.json')['data']
    c=oracle['data']['count']
    assert c['positions']==11761 and c['rejected_ep']==4 and c['attacks']==344*128
    return {'seconds':cold['seconds'],'fits':cold['seconds']<30,'oracle':sha(R/f'oracle-{name}-12.json'),
            'cold':sha(R/f'cold-{name}-12.json')}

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
    if run and not (R/'inputs.json').exists():print('Lock',build('trial'),flush=True)
    lock=verify()
    assert sha(LIVE/'timing1.json')==OLD
    prev=[x['base']['result'] for x in read(LIVE/'timing1.json')['rows']]
    cold={}
    def prepare(name):
        if run and not (R/f'cold-{name}-12.json').exists():call('cold.py',name)
        if run and not (R/f'oracle-{name}-12.json').exists():call('oracle.py',name)
        cold[name]=inspect(name)
    for name in ('base',*STAGES):prepare(name)
    readings={}
    def measure(a,b):
        if run and not (R/f'timing-{a}-{b}.json').exists():call('timing.py',a,b)
        rec=compare(a,b,prev,lock)
        readings[a+'-'+b]=rec
        print(a,b,[round(rec['all'][key],5) for key in ['paired','cpu','wall']],flush=True)
    for b in STAGES:measure('base',b)
    def floor(a,b):
        rec=readings[a+'-'+b]['all']
        return min(rec['paired'],rec['cpu'])
    def orders(a,b):
        return min(x['paired'] for x in readings[a+'-'+b]['first'].values())
    good=[b for b in STAGES if floor('base',b)>=1.04 and orders('base',b)>1]
    winner=None
    eligible=False
    if 'joint' in good:
        # A combination must also be compared to each of its components.
        for comp in ('tail','rank'):
            measure(comp,'joint')
        if min(floor(k,'joint') for k in ('tail','rank'))<1.01:
            good.remove('joint')
    if good:
        best=max(floor('base',b) for b in good)
        winner=next(b for b in good if floor('base',b)>=.99*best)
        joint='late-'+winner
        for name in ('late-core',joint):prepare(name)
        for a,b in [('base','late-core'),('base',joint),(winner,joint),('late-core',joint)]:
            measure(a,b)
        eligible=(cold[joint]['fits'] and floor('base',joint)>=1.15 and orders('base',joint)>1
                  and min(floor(a,joint) for a in (winner,'late-core'))>=1.02)
    record=dict(lock=lock,cost=cold,comparisons=readings,qualified=good,picker=winner,
                eligible=eligible)
    persist(R/'report.json',record)
    print(winner,eligible,flush=True)

if __name__=='__main__':
    assert __debug__ and sys.argv[1:] in (['run'],['verify'])
    report(sys.argv[1]=='run')

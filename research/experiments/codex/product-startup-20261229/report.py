"""Apply the predeclared throughput limits. No move proxy selects the candidate."""
from pathlib import Path
import statistics, math, sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from build import R, read, persist, ARMS, CPUS, verify, sha, LIVE, OLD

def report(arm):
    assert arm in ARMS[1:]
    lock=verify()
    rec=read(R/'inputs.json')
    base=read(R/'cold-base-12.json')
    for tag in ['base',arm]:
        c=read(R/f'cold-{tag}-12.json')
        assert c['files']==rec['engines'][tag] and c['input']==lock
        assert c['consecutive']==base['consecutive'] and c['environment']==base['environment']
        assert 0<c['seconds'] and c['runtime_bytes']<50_000_000
        assert max(c['memory'].values())<2_000_000_000
    imports={}
    for tag in ('base',arm):
        imports[tag]=[]
        for path in (R,R/'again'):
            c=read(path/f'cold-{tag}-12.json')
            assert c['files']==rec['engines'][tag] and c['input']==lock and c['again']==(path!=R)
            assert c['consecutive']==base['consecutive'] and c['check']==rec['check']
            assert max(c['memory'].values())<2e9 and c['runtime_bytes']<5e7
            imports[tag].append(c['seconds'])
    path=R/f'timing-base-{arm}.json'
    raw=read(path)
    rows=raw['rows']
    assert raw['lock']==lock and raw['trial']==arm and raw['control']=='base'
    assert sha(LIVE/'timing1.json')==OLD
    from build import sample
    prev=sample(rec['arm'])
    assert len(raw['workers'])==6
    for cpu,pair in zip(CPUS,raw['workers'],strict=True):
        assert [x['arm'] for x in pair]==['base',arm]
        assert all(x['lane']['cpu']==cpu and x['versions']==base['environment'] for x in pair)
    assert [x['slot'] for x in rows]==list(range(328))
    for j,x in enumerate(rows):
        assert x['base']['result']==prev[j]
        assert x['cpu']==CPUS[j%6] and x['first']==('base',arm)[(j%6+j//6)%2]
        outcome=x[arm]['result']
        assert outcome==x['base']['result']
        assert outcome['depth']==14 or abs(outcome['score_cp'])>29000
        assert outcome['nodes']>0 and not outcome['partial'] and not outcome['stats']['stop']
    def stats(data):
        def totals(a):
            return dict(nodes=sum(x[a]['result']['nodes'] for x in data),
                  wall=sum(x[a]['wall_ns'] for x in data)/1e9,cpu=sum(x[a]['cpu_ns'] for x in data)/1e9)
        c,d=totals('base'),totals(arm)
        ratio=d['nodes']/c['nodes']
        logs=[math.log(x[arm]['result']['nodes']*x['base']['wall_ns']/
                       (x['base']['result']['nodes']*x[arm]['wall_ns'])) for x in data]
        return dict(n=len(data),base=c,trial=d,wall_speed=ratio*c['wall']/d['wall'],
                    cpu_speed=ratio*c['cpu']/d['cpu'],paired_speed=math.exp(statistics.mean(logs)),
                    change=sum(x[arm]['result']['move']!=x['base']['result']['move'] for x in data),
                    median_cp_shift=statistics.median(abs(x[arm]['result']['score_cp']-x['base']['result']['score_cp']) for x in data))
    overall=stats(rows)
    assert overall['base']['nodes']==(42072194 if rec['arm']=='base' else 48651012)
    limit=.99
    saved=statistics.mean(imports['base'])-statistics.mean(imports[arm])
    shorter=max(imports[arm])<30 and (saved>=3 or saved>=.15*statistics.mean(imports['base']))
    accept=shorter and min(overall['cpu_speed'],overall['paired_speed'])>=limit
    splits={key:stats([x for x in rows if x['first']==key]) for key in ['base',arm]}
    record=dict(lock=lock,summary=overall,imports=imports,mean_saved=saved,first=splits,limit=limit,selected=accept,
        proof={k:sha(R/k) for k in [path.name,'cold-base-12.json',f'cold-{arm}-12.json','again/cold-base-12.json',f'again/cold-{arm}-12.json']})
    persist(R/f'report-{arm}.json',record)
    print(arm,imports,round(saved,3),overall['paired_speed'],overall['cpu_speed'],accept,flush=True)
    return accept

if __name__=='__main__':report(sys.argv[1])

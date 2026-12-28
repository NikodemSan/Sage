"""Report predeclared exact-work comparisons."""
from pathlib import Path
import sys,math,random,statistics
sys.path.insert(0,str(Path(__file__).resolve().parent))
from prepare import R,L,doc,sha,read

def run():
    d=read(R/'timing.json')
    assert d['lock']==sha(R/'frozen.json')
    rows=d['rows']
    assert [r['slot'] for r in rows]==list(range(328))
    cases=read(L/'cases.json')
    previous=read(L/'timing1.json')['rows']
    assert all(r['base']['result']==r['trial']['result']==o['base']['result'] for r,o in zip(rows,previous,strict=True))
    def factors(rows):
        return [math.log(r['base']['wall_ns']/r['trial']['wall_ns']) for r in rows]
    def group(sub):
        nodes=sum(r['base']['result']['nodes'] for r in sub)
        it=sum(len(r['base']['result']['iterations']) for r in sub)
        def total(arm,k):return sum(r[arm][k] for r in sub)
        return dict(n=len(sub),nodes=nodes,iterations=it,
            paired=math.exp(statistics.mean(factors(sub))),
            aggregate=total('base','wall_ns')/total('trial','wall_ns'),
            cpu=total('base','cpu_ns')/total('trial','cpu_ns') if total('trial','cpu_ns') else None,
            nps={a:nodes*1e9/total(a,'wall_ns') for a in ('base','trial')},
            wins=sum(r['base']['wall_ns']>r['trial']['wall_ns'] for r in sub))
    overall=group(rows)
    assert overall['nodes']==42072194 and overall['iterations']==4592
    rng=random.Random(28122660)
    f=factors(rows)
    b=sorted(math.exp(sum(rng.choices(f,k=len(f)))/len(f)) for _ in range(10000))
    splits={a:group([r for r in rows if r['first']==a]) for a in ('base','trial')}
    for lo,hi in [(0,12),(13,20),(21,28),(29,32)]:
        sub=[r for r in rows if lo<=cases[r['slot']]['pieces']<=hi]
        if sub:splits[str(lo)+'-'+str(hi)]=group(sub)
    keep=min(overall['cpu'],overall['paired'])>=1.02
    result=dict(overall=overall,interval=[b[249],b[9749]],splits=splits,carry=keep,
                timing=sha(R/'timing.json'),analysis=sha(R/'summary.py'))
    doc(R/'decision.json',result)
    print(overall,result['interval'],'carry',keep)
if __name__=='__main__':run()

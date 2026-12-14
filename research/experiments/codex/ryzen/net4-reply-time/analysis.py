"""Offline verification and opening-level analysis of the frozen three-arm screen."""
from runner import *
from statistics import mean,median
import random
def expected(s):
    w,d,l=s['wdl']
    assert min(w,d,l)>=0 and w+d+l==1000
    return (2*w+d)/2000
def flagged(r):
    return r['cpu']/r['wall']<.9 or r['wall']>1530 or (r['stopped'] and r['wall']<1470)
def compare(rows,data,a,b,bad):
    changes=[]
    for j in range(144):
        for rep in range(2):
            v=rows[j,rep]
            m,n=v[a]['move'],v[b]['move']
            item=dict(index=j,rep=rep,m=m,n=n,delta=[0.,0.],cp=[0,0],close=False,competitive=False)
            if m!=n:
                x,y=data[j][m],data[j][n]
                item.update(delta=[expected(x[d])-expected(y[d]) for d in ['20','22']],
                            cp=[x[d]['cp']-y[d]['cp'] for d in ['20','22']],
                            close=abs(y['22']['cp'])<=100,competitive=abs(y['22']['cp'])<=200)
            changes.append(item)
    def avg(s,i=1):return mean(t['delta'][i] for t in s) if s else 0.
    def counts(s):return [sum(min(t['cp'])>=40 for t in s),sum(max(t['cp'])<=-40 for t in s)]
    pairs=[changes[2*j:2*j+2] for j in range(144)]
    opening=[avg(pair) for pair in pairs]
    rng=random.Random(141260)
    boot=sorted(sum(rng.choices(opening,k=144))/144 for _ in range(10000))
    stable=[t for x,y in pairs if (x['m'],x['n'])==(y['m'],y['n']) for t in [x]]
    close=[t for t in changes if t['close']]
    out=dict(arms=[a,b],net_expected=avg(changes),d20=avg(changes,0),passes=[avg(changes[i::2]) for i in [0,1]],
             bootstrap95=[boot[249],boot[9749]],differences=sum(t['m']!=t['n'] for t in changes),
             material=counts(changes),close_material=counts(close),stable_count=len(stable),stable_expected=avg(stable),
             clean_expected=avg([t for t in changes if t['index'] not in bad]),
             competitive_contribution=sum(t['delta'][1] for t in changes if t['competitive'])/288,
             deltas=[t for t in changes if t['m']!=t['n']])
    out['pass']=bool(min(out['passes'])>0 and min(out['d20'],out['clean_expected'],out['competitive_contribution'],out['stable_expected'])>0
                     and out['close_material'][0]>=out['close_material'][1])
    return out
def evaluate():
    p=validated();rows=pairs();cases=read(R/'timed-cases.json')
    jobs=read(O/'jobs.json');data={};digests={}
    assert jobs['plan']==sha(O/'plan.json') and jobs['verification']==[sha(folder(i)/'verification.json') for i in range(6)]
    assert {j:m for lane in jobs['lanes'] for j,m in lane}==disagreements(rows)
    for j,moves in disagreements(rows).items():
        path=O/'grades'/f'{j}.json';g=read(path)
        assert g['index']==j and g['game']==cases[j]['game'] and g['jobs']==sha(O/'jobs.json')
        assert sorted(g['scores'])==moves and g['engine']['name']=='Stockfish 18'
        for m,x in g['scores'].items():
            assert set(x)=={'20','22'}
            for y in x.values():
                pos=chess.Board(cases[j]['fen'])
                assert y['pv'][0]==m and y['nodes']>0 and 0<=expected(y)<=1
                for u in y['pv']:pos.push_uci(u)
        data[j]=g['scores'];digests[str(j)]=sha(path)
    timing={};bad={j for (j,r),v in rows.items() if any(flagged(row) for row in v.values())}
    for a in ARMS:
        s=[z[a] for z in rows.values()]
        timing[a]=dict(median_cpu_share=median(t['cpu']/t['wall'] for t in s),
            depth=mean(t['depth'] for t in s),nodes=mean(t['nodes'] for t in s),partial=sum(t['partial'] for t in s),
            flagged=sum(map(flagged,s)),overruns=sum(t['wall']>1530 for t in s),max_ms=max(t['wall'] for t in s),
            median_ms=median(t['wall'] for t in s),p95_ms=sorted(t['wall'] for t in s)[273],
            repeated=sum(rows[j,0][a]['move']==rows[j,1][a]['move'] for j in range(144)))
    shares=[v['median_cpu_share'] for v in timing.values()]
    clean=len(bad)<=14 and max(shares)-min(shares)<=.02
    results=[compare(rows,data,a,b,bad) for a,b in [('near','pin'),('near','first'),('first','pin')]]
    gate='review for paired match' if clean and all(t['pass'] for t in results[:2]) else ('timing inconclusive' if not clean else 'park')
    return dict(plan=sha(O/'plan.json'),jobs=sha(O/'jobs.json'),positions=len(cases),decisions=len(rows)*3,
        graded=len(data),grade_hashes=digests,flagged=sorted(bad),timing=timing,comparison=results,decision=gate)
if __name__=='__main__':
    result=evaluate()
    assert result==read(O/'SUMMARY.json')
    print(result['decision'],result['decisions'],result['graded'])


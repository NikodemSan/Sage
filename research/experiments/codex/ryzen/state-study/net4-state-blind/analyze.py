"""Score all prospectively sampled decisions, counting all agreements at zero."""
from grade import *
import numpy as np
from statistics import mean,median
def clip(z):return min(300,max(-300,z))
def load():
    meta=json.load(open('grading.json'))
    assert meta['sf']==sha(sf) and meta['blind']==sha('blind.json') and meta['script']==sha('grade.py')
    blind=json.load(open('blind.json'));graded={}
    for i,c in enumerate(cpus):
        rows=list(map(json.loads,open(f'sf{c}.jsonl')))
        for j,q in zip(blind[i::6],rows,strict=True):
            assert j['key']==q['key'] and q['key'] not in graded
            assert list(q['lines'])==j['moves']
            a,b=[line[-1]['cp'] for line in q['lines'].values()]
            assert bool(q['deep'])==(abs(a-b)>=40)
            if q['deep']:assert list(q['deep'])==j['moves']
            for m,trace in list(q['lines'].items())+list(q['deep'].items()):
                assert all(t['pv'][0]==m and sum(t['wdl'])==1000 for t in trace)
            graded[q['key']]=q
    data=json.load(open('decisions.json'))
    assert set(graded)=={r['key'] for r in data if len(set(r['choices'].values()))==2}
    for r in data:
        q=graded.get(r['key'])
        r['diff']=bool(q);r['deep']=bool(q and q['deep'])
        r['depth_delta']=r['details']['F']['depth']-r['details']['W']['depth']
        r['work_delta']=r['details']['F']['nodes']-r['details']['W']['nodes']
        r['grades']={}
        for label in ['early','main','refined']:
            vals={};prob={}
            if q:
                for arm,u in r['choices'].items():
                    tr=(q['deep'] if label=='refined' and q['deep'] else q['lines'])[u]
                    x=next(t for t in reversed(tr) if t['nodes']<=160000) if label=='early' else tr[-1]
                    vals[arm]=x['cp']
                    prob[arm]=(x['wdl'][0]+.5*x['wdl'][1])/1000
            r['grades'][label]=vals
            r[label]=clip(vals['F'])-clip(vals['W']) if vals else 0
            r[label+'_raw']=vals['F']-vals['W'] if vals else 0
            r[label+'_wdl']=prob['F']-prob['W'] if prob else 0
    return data
def timing(rows):
    x=[r for r in rows if not r['forced'] and all(abs(v['score'])<=29000 for v in r['details'].values())]
    d={}
    for arm in 'WF':
        a=[r['details'][arm] for r in x]
        ms=[z['ms'] for z in a]
        d[arm]=dict(n=len(a),median_ms=median(ms),max_ms=max(ms),p95_ms=float(np.percentile(ms,95)),over=sum(m>1575 for m in ms),
                    mean_nodes=mean(z['nodes'] for z in a),mean_depth=mean(z['depth'] for z in a),median_reset_ms=median(z['reset'] for z in a),partials=sum(z['partial'] for z in a))
    d['ok']=abs(d['F']['median_ms']/d['W']['median_ms']-1)<=0.01 and all(d[arm]['over']/d[arm]['n']<=.02 for arm in 'WF')
    d['depth_loss']=sum(r['depth_delta']<0 for r in x)
    d['depth_gain']=sum(r['depth_delta']>0 for r in x)
    d['median_depth_delta']=median(r['depth_delta'] for r in x)
    return d
def count(z):
    return dict(up=sum(v>0 for v in z),down=sum(v<0 for v in z),tie=z.count(0),large_up=sum(v>=70 for v in z),large_down=sum(v<=-70 for v in z),avg=mean(z))
def cohort(rows,selective=False):
    groups=sorted({x['id'] for x in rows})
    out={'n':len(rows),'openings':len(groups)}
    if not rows:return out
    allow=lambda r: not (selective and r['predicted'])
    val=lambda r,k:r[k] if allow(r) else 0
    out['eligible']=sum(allow(r) for r in rows)
    out['different']=sum(allow(r) and r['diff'] for r in rows)
    out['depth_mean']=mean(val(r,'depth_delta') for r in rows)
    out['deep_rechecks']=sum(allow(r) and r['deep'] for r in rows)
    indices=np.random.default_rng(15122240).integers(0,len(groups),size=(20000,len(groups)))
    for k in ('main','refined','early','main_wdl','refined_wdl'):
        scores=[val(r,k) for r in rows]
        agg={i:mean(val(r,k) for r in rows if r['id']==i) for i in groups}
        arr=np.asarray(list(agg.values()),dtype=float)
        stats=count(scores) if 'wdl' not in k else {}
        if 'wdl' not in k:stats['raw_counts']=count([val(r,k+'_raw') for r in rows])
        stats.update(opening_mean=mean(agg.values()),ci=np.quantile(arr[indices].mean(axis=1),[.025,.975]).tolist(),
                     splits=[mean([v for i,v in agg.items() if i%2==s]) if any(i%2==s for i in agg) else None for s in (0,1)],
                     opening_up=sum(v>0 for v in agg.values()),opening_down=sum(v<0 for v in agg.values()))
        out[k]=stats
    m=out['main']
    out['passes_quality']=m['ci'][0]>0 and all(s is not None and s>0 for s in m['splits']) and m['large_down']<=m['large_up'] and out['refined']['opening_mean']>0
    return out
def report(data):
    pause={row[0] for row in json.load(open('interruption.json'))['before'].values()}
    clean=[r for r in data if r['id'] not in pause]
    runs={}
    for name,rows in [('all',data),('uninterrupted',clean)]:
        t=timing(rows)
        runs[name]=dict(timing=t,always=cohort(rows),selective=cohort(rows,True),predicted=cohort([r for r in rows if r['predicted']]),unexpected=cohort([r for r in rows if not r['predicted']]))
        runs[name]['advance']=t['ok'] and any(runs[name][k]['passes_quality'] for k in ('always','selective'))
    for key,func in [('FW',lambda r:r['order']=='FW'),('WF',lambda r:r['order']=='WF'),('white',lambda r:r['p']%2==0),('black',lambda r:r['p']%2==1),('tt_missing',lambda r:r['ttdepth']<0),('tt_present',lambda r:r['ttdepth']>=0)]:
        runs[key]=cohort([r for r in data if func(r)])
    save('scored.json',data)
    save('summary.json',runs)
    for name in ('all','uninterrupted'):
        print(name,runs[name]['timing'])
        for k in ('always','selective','predicted','unexpected'):
            v=runs[name][k];m=v['main']
            print(k,v['n'],v['different'],m['up'],m['tie'],m['down'],m['large_up'],m['large_down'],round(m['opening_mean'],3),m['ci'],m['splits'],round(v['refined']['opening_mean'],3),round(v['main_wdl']['opening_mean'],5))
        print('advance',runs[name]['advance'])
if __name__=='__main__':report(load())

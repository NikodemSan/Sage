"""Independent recount directly from lane and Stockfish traces, using the standard library."""
from pathlib import Path
from statistics import mean
import json,math,hashlib
def read(f):return json.loads(Path(f).read_bytes())
def rows(p):return [json.loads(l) for f in sorted(Path('.').glob(p)) for l in f.open()]
def check():
    data=read('summary.json');audit=read('audit.json')
    for p,h in {**audit['streams'],**audit['hashes']}.items():
        assert hashlib.sha256(Path(p).read_bytes()).hexdigest()==h
    scores={x['key']:x for x in rows('sf*.jsonl')}
    games=rows('lane*.jsonl')
    interrupted=read('interruption.json')['before']
    interrupted_ids={i for i,p,n in interrupted.values()}
    assert len(interrupted_ids)==6
    pauses={ (i,p+1) for i,p,n in interrupted.values() }
    observed={(x[1],x[2]) for x in audit['over3000'] if x[4]>1000000}
    assert pauses==observed
    counts=[];conf=[]
    for x in games:
        if x['type']!='move' or len(x['results'])!=2:continue
        op=x['id'];p=x['p'];k=f'{op}-{p}'
        a,b=[x['results'][t]['u'] for t in 'WF']
        gg=[]
        for label in ['main','refined','early']:
            if a==b:
                assert k not in scores
                gg.append(0)
                continue
            sc=scores[k]
            vals=[]
            for u in (a,b):
                tr=(sc['deep'] if label=='refined' and sc['deep'] else sc['lines'])[u]
                s=[r for r in tr if label!='early' or r['nodes']<=160000][-1]
                assert s['pv'][0]==u
                vals.append(min(300,max(-300,s['cp'])))
            gg.append(vals[1]-vals[0])
        counts.append((op,x['predicted'],a!=b,gg))
        if abs(gg[0])>=40:conf.append((k,gg[0],gg[1]))
    for name in ('all','uninterrupted'):
        take=[v for v in counts if name=='all' or v[0] not in interrupted_ids]
        for mode in ('always','selective','unexpected','predicted'):
            d=data[name][mode]
            subset=[v for v in take if mode not in ('unexpected','predicted') or v[1]==(mode=='predicted')]
            assert len(subset)==d['n']
            assert sum(v[2] and (mode!='selective' or not v[1]) for v in subset)==d['different']
            for j,key in enumerate(('main','refined','early')):
                groups={}
                for op,pred,diff,vals in subset:
                    groups.setdefault(op,[]).append(0 if mode=='selective' and pred else vals[j])
                pooled=[v for z in groups.values() for v in z]
                assert math.isclose(mean(map(mean,groups.values())),d[key]['opening_mean'],abs_tol=1e-9)
                assert [sum(x>0 for x in pooled),sum(x<0 for x in pooled),pooled.count(0),sum(x>=70 for x in pooled),sum(x<=-70 for x in pooled)]==[d[key][f] for f in ('up','down','tie','large_up','large_down')]
    print('Recount passed',len(counts),'pairs',len(scores),'disagreements',len(pauses),'interrupted searches')
    print('Largest differences at 800k and when rechecked',conf)
if __name__=='__main__':check()

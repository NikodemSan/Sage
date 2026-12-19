"""Secondary paired checks for completed, independently replayed matches only."""
from pathlib import Path
import hashlib,json,collections,math,sys,os
os.environ.update(OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1')
import numpy as np
def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def nullprob(d):
    """Two-sided sign flips of the observed nonzero pair or cluster totals."""
    ways={0:1}
    for a in d:
        if a:
            t=collections.Counter()
            for k,v in ways.items():
                t[k+a]+=v
                t[k-a]+=v
            ways=dict(t)
    edge=abs(sum(d))
    return sum(v for k,v in ways.items() if abs(k)>=edge)/sum(ways.values())
def interval(bins):
    rng=np.random.default_rng(18122210)
    keys=sorted(bins)
    groups=np.array([[sum(bins[k]),len(bins[k])] for k in keys])
    w=rng.multinomial(len(keys),np.ones(len(keys))/len(keys),size=20000)
    sums,counts=(w@groups).T
    a=groups.sum(0)
    one=.5+(a[0]-groups[:,0])/(4.*(a[1]-groups[:,1]))
    return dict(clusters=len(keys),largest=int(groups[:,1].max()),score95=np.quantile(.5+sums/(4.*counts),[.025,.975]).tolist(),
                inclusive_signflip=nullprob(groups[:,0].tolist()),range_dropping_one=[float(min(one)),float(max(one))])
def compute(p):
    read=lambda k:json.loads((p/k).read_bytes())
    paths=['pairs.json','profile.json','evidence/plan.json','evidence/SUMMARY.json','opening-audit.json','recount.log','MATCH.md']
    sources={name:sha(p/name) for name in paths}
    assert read('evidence/job-status.json')['status']=='verified'
    s=read('evidence/SUMMARY.json')
    assert s['usable_as_strength_screen'] and sources['evidence/plan.json']==s['plan_sha256']
    assert sources['evidence/SUMMARY.json']==read('profile.json')['hash']['summary']
    pairs=read('pairs.json')
    assert 2*len(pairs)==s['games'] and len(set(r['fen'] for r in pairs))==len(pairs)
    penta=[0]*5
    d=[]
    groups=collections.defaultdict(list)
    lanes=collections.defaultdict(list)
    issues=collections.defaultdict(list)
    table=read('evidence/plan.json')['schedule']
    cpu={r['fen']:int(k) for k,v in table.items() for r in v}
    assert len(cpu)==len(pairs)
    for r in pairs:
        code,issue,num=r['common'].split('-')
        assert len(code)==3 and issue.startswith('twic')
        x=r['white']+r['black']
        assert x*.5==r['pair_mean'] and x*2 in range(5)
        z=int(2*x)-2
        penta[z+2]+=1
        d.append(z)
        groups[code].append(z)
        issues[issue].append(z)
        lanes[cpu[r['fen']]].append(z)
    assert penta==s['pentanomial'] and abs(.5+sum(d)/4./len(d)-s['trial_fraction'])<1e-10
    def subset(m):return {k:[len(v),.5+sum(v)/4./len(v)] for k,v in m.items()}
    return dict(files=sources,code=sha(Path(__file__)),score=s['trial_fraction'],primary95=s['paired_95_score'],
                pair_better=sum(z>0 for z in d),pair_tied=d.count(0),pair_worse=sum(z<0 for z in d),
                two_sided_exact_signflip=nullprob(d),eco=interval(groups),by_issue=subset(issues),by_core=subset(lanes))
if __name__=='__main__':
    assert nullprob([0,0,0])==1 and nullprob([1,1,1,1])==.125 and nullprob([2,1,-1])==.75
    for name in sys.argv[1:]:
        p=Path(name)
        result=compute(p)
        with (Path(__file__).parent/('robust-'+p.name+'.json')).open('x') as f:json.dump(result,f,indent=2)
        print(p.name,{k:v for k,v in result.items() if k not in ['files','code','by_core']})

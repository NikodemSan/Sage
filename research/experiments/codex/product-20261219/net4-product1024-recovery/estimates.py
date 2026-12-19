"""Separate descriptive estimation on complete reversal pairs. No promotion decisions."""
import math,random,statistics
from collections import defaultdict,Counter
import numpy as np
def elo(score):
    return 400*math.log10(score/(1-score)) if 0<score<1 else None
def stats(games):
    scores=[g['score'] for g in games]
    return dict(n=len(games),wdl=[scores.count(x) for x in (1,.5,0)],score=statistics.mean(scores))
def paired(pairs):
    q=[(a['score']+b['score'])/2 for a,b in pairs]
    n=len(q)
    out=stats([g for pair in pairs for g in pair])
    s=statistics.mean(q)
    assert s==out['score']
    rng=random.Random(12122026)
    dist=sorted(sum(rng.choices(q,k=n))/n for _ in range(20000))
    lo,hi=dist[500],dist[19499]
    counts=[q.count(i/4) for i in range(5)]
    rng2=np.random.default_rng(18122026)
    other=rng2.multinomial(n,np.array(counts)/n,size=50000)@np.arange(5)/(4*n)
    second=np.percentile(other,[2.5,97.5]).tolist()
    assert max(abs(a-b) for a,b in zip(second,[lo,hi]))<.015
    freq=Counter({0:1})
    for v in q:
        a=abs(round(4*v-2))
        if not a:continue
        f=Counter()
        for k,w in freq.items():
            f[k+a]+=w
            f[k-a]+=w
        freq=f
    tail=abs(round((s-.5)*4*n))
    p=sum(w for k,w in freq.items() if abs(k)>=tail)/sum(freq.values())
    out.update(n_pairs=n,paired_95_score=[lo,hi],independent_95=second,
               descriptive_elo=elo(s),paired_95_elo=[elo(lo),elo(hi)],pentanomial=counts,
               nominal_two_sided_sign_flip=p,pairs_plus_equal_minus=[sum(x>.5 for x in q),counts[2],sum(x<.5 for x in q)])
    return out
def analysis(games,audit):
    groups=defaultdict(list)
    eco=defaultdict(list)
    pairs=defaultdict(list)
    sums=defaultdict(Counter)
    peaks=defaultdict(Counter)
    terms=Counter()
    for g in games:
        a=audit[g['fen']]
        assert a['san']==g['san'] and g['opening']==f"{a['code']}-twic{a['issue']}-{a['game']}"
        w=g['white']=='trial'
        for key in [g['source_run'],'cpu'+str(g['cpu']),'white' if w else 'black','twic'+a['issue'],
                    'equal' if not a['cp'] else 'favoured' if (a['cp']>0)==w else 'disadvantaged']:
            groups[key].append(g)
        pairs[g['opening']].append(g)
        eco[a['code']].append(g['score'])
        terms[g['termination']]+=1
        for arm,m in g['metrics'].items():
            for x in ('calls','nodes','ms','tablebase'):sums[arm][x]+=m[x]
            for x in ('max_ms','import_ms'):peaks[arm][x]=max(peaks[arm][x],m[x])
            if m['calls']:peaks[arm]['min_margin_ms']=min(peaks[arm].get('min_margin_ms',1e9),m['min_ms'])
    assert len(pairs)==len(audit)==180
    blocks=defaultdict(list)
    for pair in pairs.values():
        a,b=pair
        assert a['white']==b['black'] and a['fen']==b['fen'] and a['round']!=b['round']
        blocks['all'].append(pair)
        if a['source_run']==b['source_run']:
            blocks['without_split'].append(pair)
            blocks[a['source_run']].append(pair)
        else:groups['split'].extend(pair)
    assert [len(blocks[k]) for k in ('original','supplement','without_split')]==[130,48,178]
    # Resample ECO groups as whole clusters, weighting each draw by actual games.
    z=np.array([[sum(scores),len(scores)] for scores in eco.values()],dtype='f8')
    choices=np.random.default_rng(191219).multinomial(len(eco),[1/len(eco)]*len(eco),size=20000)
    point,count=(choices@z).T
    return dict(groups={k:stats(x) for k,x in groups.items()},terms=terms,
                blocks={k:paired(rows) for k,rows in blocks.items()},
                eco_count=len(eco),eco_95=np.percentile(point/count,[2.5,97.5]).tolist(),
                totals=sums,extremes=peaks)

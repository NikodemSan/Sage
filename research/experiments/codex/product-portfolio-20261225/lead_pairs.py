"""Paired uncertainty and when the lead is first present. No new games."""
from leads import ROOT,LEVELS,gzip,index,json,sha,one_lane,save


def main():
    one_lane()
    import numpy as np
    parts=json.loads((ROOT/'leads.json').read_bytes())
    f=ROOT/'paths.jsonl.gz'
    assert parts['paths']==sha(f)
    all_games=list(map(json.loads,gzip.decompress(f.read_bytes()).splitlines()))
    assert len(all_games)==parts['games']
    rng=np.random.default_rng(25122617)
    by={}
    for tag in index():
        name=tag['trial']
        games=[r for r in all_games if r['tag']==name]
        assert len(games)==int(tag['games'])
        count=len(games)//2
        for a,b in zip(games[::2],games[1::2],strict=True):
            assert a['opening']==b['opening'] and not a['trial_white'] and b['trial_white']
        draws=rng.multinomial(count,np.full(count,1/count),20000)
        cols={}
        for level in LEVELS:
            key=str(level)
            hits=[g['leads'].get(key,[0,None,None,999]) for g in games]
            for move in (20,30,40,50,999):
                cols[key+'-'+str(move)]=np.array([h[0] if h[3]<=move else 0 for h in hits])
        cols['final']=np.array([r['y'] for r in games])
        m=np.asarray(list(cols.values())).T.reshape(count,2,len(cols)).sum(1).astype(float)
        bounds=np.quantile((draws@m)/len(games)*100,[.025,.975],axis=0)
        estimates={}
        for j,k in enumerate(cols):
            total=int(m[:,j].sum())
            if k=='final':
                assert total==int(tag['W'])-int(tag['L'])
            estimates[k]=dict(margin=total,per_100=total*100/len(games),ci95=bounds[:,j].tolist(),
                hit_tie_miss=[int((m[:,j]>0).sum()),int((m[:,j]==0).sum()),int((m[:,j]<0).sum())])
        by[name]=estimates
    save('paired.json',dict(code=sha(ROOT/'lead_pairs.py'),input=sha(ROOT/'leads.json'),groups=by))
    for name in ('product-fresh','product-repaired','product','512','2048','shared'):
        k=by[name]
        print(name,[k[str(level)+'-999']['margin'] for level in LEVELS],
              [k['100-'+str(m)]['margin'] for m in (20,30,40,50)],k['100-999'])


if __name__=='__main__':
    assert __debug__
    main()

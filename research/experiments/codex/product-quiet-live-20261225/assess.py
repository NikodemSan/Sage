"""Paired time to depth, cost per node, displacement and spending decision."""
from resource_lane import pin
from build import R,read,verify,sha,persist
import sys


def main(attempt):
    pin(10)
    import numpy as np
    assert __debug__
    source=R/('timing%d.json'%attempt)
    data=read(source)
    lock=verify()
    assert data['meta']['lock']==lock and data['meta']['attempt']==attempt
    assert all(sha(R/k)==v for k,v in data['meta']['sources'].items())
    decisions=read(R/'decisions.json')
    caps={k:read(R/('cap_'+k+'.json'))['rows'] for k in ('base','trial')}
    starts={}
    for arm in ('base','trial'):
        for v in (12,14):
            name='cold-%s-%d.json'%(arm,v)
            t=read(R/name)
            assert t['input']==lock and t['script']==sha(R/'cold.py')
            starts[name]=dict(sha=sha(R/name),seconds=t['seconds'],size=t['runtime_bytes'],ok=t['under_30_s'])
    missing=[]
    good=[]
    prefixes=[0,0]
    lane=data['meta']['lanes']
    for i,row in enumerate(data['rows']):
        assert row['slot']==i and row['cpu']==lane[i%len(lane)]
        assert row['first']==('trial' if (i//len(lane)+i%len(lane))%2 else 'base')
        both=True
        for j,k in enumerate(('base','trial')):
            t=row[k]
            r=t['result']
            a=caps[k][i]['result']['iterations']
            b=r['iterations']
            n=min(len(a),len(b))
            assert n==t['prefix'] and a[:n]==b[:n]
            prefixes[j]+=n
            if r['depth']<14:
                both=False
                assert abs(r['score_cp'])>29000
        if not both:
            missing.append(i)
        else:
            good.append(row)
    assert len(good)+len(missing)==328 and len(good)>280
    rng=np.random.default_rng(25122615)
    def stats(sel):
        boot=rng.multinomial(len(sel),np.full(len(sel),1/len(sel)),20000)
        def arm(name):
            return np.asarray([[r[name]['result']['nodes'],r[name]['wall_ns'],r[name]['cpu_ns']] for r in sel],float)
        a,b=arm('base'),arm('trial')
        ok=(a[:,2]>0)&(b[:,2]>0)
        assert (a[:,:2]>0).all() and (b[:,:2]>0).all()
        out=dict(roots=len(sel),zero_cpu_pairs=int((~ok).sum()),totals=[a.sum(0).tolist(),b.sum(0).tolist()])
        for k,j in [('nodes',0),('wall',1),('cpu',2),('wall_per_node',1),('cpu_per_node',2)]:
            mask=ok if j==2 else np.ones(len(sel),bool)
            ratios=b[mask,j]/a[mask,j]
            if 'per_node' in k:
                ratios/=b[mask,0]/a[mask,0]
            samples=boot[:,mask]
            mean=np.log(ratios).mean()
            draws=np.exp((samples @ np.log(ratios))/samples.sum(1))
            out[k]=dict(geomean=np.exp(mean),median=np.median(ratios),
                        ci95=np.quantile(draws,[.025,.975]).tolist(),
                        faster=int((ratios<1).sum()),p10_p90=np.quantile(ratios,[.1,.9]).tolist())
        return out
    s=stats(good)
    order={k:stats([r for r in good if r['first']==k]) for k in ('base','trial')}
    by_lane={str(i):stats([r for r in good if r['cpu']==i]) for i in lane}
    d=decisions['all']
    release_ok=all(t['ok'] for t in starts.values())
    wall=s['wall']['geomean']
    worth=wall<=1.03 or (wall<=1.08 and d['cp']['mean']>=1 and d['expected']['mean']>0)
    allow=bool(release_ok and decisions['screen_no_large_warning'] and worth)
    persist(R/('screen%d.json'%attempt),dict(lock=lock,input=sha(source),analysis=sha(R/'assess.py'),
        startup=starts,early_terminal_pairs=missing,completed_prefixes=prefixes,summary=s,
        by_first=order,by_lane=by_lane,cost_gate=bool(worth),games_if_undisturbed=allow))
    print('early terminal',missing,'prefixes',prefixes,'zeros',s['zero_cpu_pairs'])
    for k in ('nodes','wall','cpu','wall_per_node','cpu_per_node'):
        print(k,round(s[k]['geomean'],4),np.round(s[k]['ci95'],4),round(s[k]['median'],4))
    print('by first',[round(q['wall']['geomean'],4) for q in order.values()])
    print('by lane',[round(q['wall']['geomean'],4) for q in by_lane.values()])
    print('games if undisturbed',allow)


if __name__=='__main__':
    main(int(sys.argv[1]))

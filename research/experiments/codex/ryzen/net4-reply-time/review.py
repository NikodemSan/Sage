"""Post-run sensitivity checks using saved moves and integer WDL counts only."""
from analysis import *
from collections import Counter
def review():
    s=read(O/'SUMMARY.json')
    assert s==evaluate()
    assert sha(O/'plan.json')=='24871b853f2618464bce25205e69891a6824058fdd85f60f60ced16242447b65'
    assert read(O/'job-status.json')['status']=='verified'
    data={};by_cpu=Counter();by_phase=Counter();bad=set();low=late=0
    for i,cpu in enumerate(CPUS):
        for phase in range(6):
            x=read(folder(i)/f'phase-{phase}.json')
            for t in x['rows']:
                j=t['index'];key=(j,phase//3,x['arm'])
                assert key not in data
                data[key]=t
                if flagged(t):
                    bad.add(j);by_cpu[str(cpu)]+=1;by_phase[str(phase)]+=1
                low+=t['cpu']<.9*t['wall']
                late+=t['wall']>1530
    assert len(data)==864 and sorted(bad)==s['flagged']
    noisy=set();swaps=[];short=0;percase={}
    for j in range(144):
        for arm in ARMS:
            x,y=[data[j,r,arm] for r in [0,1]]
            n=min(x['depth'],y['depth'])
            assert x['iterations'][:n]==y['iterations'][:n]
            if min(x['nodes'],y['nodes'])<.9*max(x['nodes'],y['nodes']):
                noisy.add(j);short+=1
            if x['move']!=y['move']:swaps.append([j,arm])
        if (O/f'grades/{j}.json').exists():
            percase[j]=read(O/f'grades/{j}.json')['scores']
    def points(x):
        w,d,l=x['wdl']
        return w-l
    groups={}
    for z in s['comparison']:
        a,b=z['arms'];diff={};gains=[];losses=[];counts=0
        for j in range(144):
            delta=[]
            for rep in [0,1]:
                m,n=[data[j,rep,t]['move'] for t in [a,b]]
                if m==n:delta.append(0);continue
                counts+=1
                x,y=[percase[j][u] for u in [m,n]]
                delta.append(points(x['22'])-points(y['22']))
                cp=[x[d]['cp']-y[d]['cp'] for d in ['20','22']]
                if min(cp)>=40:gains.append(j)
                if max(cp)<=-40:losses.append(j)
            diff[j]=sum(delta)/4000
        value=mean(diff.values())
        assert math.isclose(value,z['net_expected'],abs_tol=1e-12)
        assert [len(gains),len(losses)]==z['material'] and counts==z['differences']
        omit={j:(sum(diff.values())-v)/143 for j,v in diff.items()}
        def sub(exclude):
            vals=[v for j,v in diff.items() if j not in exclude]
            return [len(vals),mean(vals)]
        groups[a+'-'+b]=dict(gain_by_position=gains,loss_by_position=losses,
            distinct_differences=len({t['index'] for t in z['deltas']}),positive=sum(v>0 for v in diff.values()),negative=sum(v<0 for v in diff.values()),
            unflagged=sub(bad),similar_work_across_repeats=sub(noisy),both=sub(noisy|bad),
            min_omit=min(omit.values()),max_omit=max(omit.values()),
            swings=[dict(index=j,delta=v,without=omit[j]) for j,v in sorted(diff.items(),key=lambda p:-abs(p[1])) if v])
    return dict(summary=sha(O/'SUMMARY.json'),flags_by_cpu=dict(by_cpu),flags_by_phase=dict(by_phase),
                low_cpu=low,late=late,work_variation_pairs=short,flipped=swaps,comparisons=groups)
if __name__=='__main__':
    result=review()
    path=R/'review.json'
    if not path.exists():save(path,result)
    assert read(path)==result
    print('Verified WDL, paired counts, same-arm iteration prefixes, timing and sensitivity.')


from counts import *
def analyze():
    grades={}; rows=[]; matches=np.zeros(4,int)
    for j,c in enumerate(CASES):
        if not c['test']:continue
        obj=read(R/f'root/{j:03}.json')
        assert obj['ref']['its']==c['its'] and obj['ref']['n']==c['its'][-1]['nodes']
        ref=obj['ref']['m']
        if (R/f'grades/{j}.json').exists():
            score=read(R/f'grades/{j}.json')
            assert score['index']==j and score['jobs']==sha(R/'jobs.json')
            grades[j]=score['scores']
        p,l,tr,w=data(j)
        expected=choose(j)
        assert len(obj['pairs'])==len(expected)
        for z,pair in enumerate(obj['pairs']):
            matches+=[pair['target'][v]==pair['control'][v] for v in ['reason','d','rank','ply']]
            for group,target in pair.items():
                i,r=target['i'],target['rank']
                for k,val in expected[z][group].items():assert target[k]==val
                t=tr[i,r];a=target['run'];v=a['trace']
                assert v[0]==1 and v[2]==t[5] and a['n']==obj['ref']['n']
                if v[6]:assert v[4]==t[15] and v[5]==t[18]
                if target['reason']==6:assert a['its']==c['its'] and a['m']==ref
                origin=next(q['depth'] for q in c['its'] if q['nodes']>=target['entry'])
                changed=ref!=a['m']
                eq=target.get('sameDepth',{})
                if changed:assert eq['d']==len(c['its']) and eq['trace'][6] and eq['trace'][4]==t[15]
                if not changed:assert not eq
                its=eq['its'] if changed else a['its']
                immediate=next((item['move']!=c['its'][origin-1]['move'] for item in its if item['depth']==origin),None)
                def delta(d):
                    if not changed:return 0
                    def side(m):
                        w,dr,l=grades[j][m][str(d)]['wdl']
                        return (2*w+dr)/20.
                    return round(side(a['m'])-side(ref),4)
                rows.append(dict(j=j,family=c['eco'][:2],pair=z,group=group,entry=int(p[i,0]),ref=ref,move=a['m'],start=origin,
                    final=len(c['its']),d=target['d'],rank=r,reason=names[w[i,r]],noQuiet=bool(l[i,7]==0),complete=bool(v[6]),
                    cut=bool(t[15]>=0),durable=bool(t[9]==3 and min(t[15:18])>=0),depth=a['d'],partial=a['partial'],
                    changed=changed,sameDepth=eq.get('m'),retained=changed and eq['m']==a['m'],immediate=immediate,delta20=delta(20),delta22=delta(22)))
    assert len(rows)==1244
    def stats(v):
        vals=np.array([r['delta22'] for r in v])
        return dict(n=len(v),positions=len(set(r['j'] for r in v)),complete=sum(r['complete'] for r in v),changed=sum(r['changed'] for r in v),
           games=len(set(r['j'] for r in v if r['changed'])),retained=sum(r['retained'] for r in v),immediate=sum(bool(r['immediate']) for r in v if r['changed']),
           gain=int((vals>0).sum()),loss=int((vals<0).sum()),sum20=round(sum(r['delta20'] for r in v),4),sum22=round(float(sum(vals)),4) if v else 0)
    out=dict(matches=matches.tolist())
    for group in ['target','control']:
        v=[r for r in rows if r['group']==group]
        out[group]=dict(all=stats(v),unchangedLocal=stats([r for r in v if not r['cut']]),cut=stats([r for r in v if r['cut']]),durable=stats([r for r in v if r['durable']]),noQuiet=stats([r for r in v if r['noQuiet']]),retained=stats([r for r in v if r['retained']]))
        for k in names[1:]:out[group][k]=stats([r for r in v if r['reason']==k])
    by={}
    for j in sorted(set(r['j'] for r in rows)):
        v=[r for r in rows if r['j']==j]
        by[j]=dict(family=v[0]['family'])
        for label in ['target','control']:
            a=[r for r in v if r['group']==label]
            by[j][label]=dict(mean=[sum(r[k] for r in a)/len(a) for k in ['delta20','delta22']],changed=sum(r['changed'] for r in a))
    fam,idx=np.unique([a['family'] for a in by.values()],return_inverse=True)
    reps=np.random.default_rng(141244).multinomial(len(fam),np.ones(len(fam))/len(fam),10000)
    for label in ['target','control','paired']:
        x=np.array([a['target']['mean'] for a in by.values()])
        y=np.array([a['control']['mean'] for a in by.values()])
        val=dict(target=x,control=y,paired=x-y)[label]
        z=val[:,1]
        ci=np.percentile((reps@np.bincount(idx,weights=z))/(reps@np.bincount(idx)),[2.5,97.5])
        omit=(sum(z)-z)/(len(z)-1)
        out[label+'ByPosition']=dict(mean=val.mean(0).tolist(),ci=ci.tolist(),leaveOne=[min(omit),max(omit)],up=int((z>0).sum()),down=int((z<0).sum()))
    return rows,out,by
if __name__=='__main__':
    rows,out,by=analyze()
    if (R/'decisions.json').exists():assert read(R/'decisions.json')==rows
    else:save(R/'decisions.json',rows)
    save(R/'summary.json',out);save(R/'positions.json',by)
    print(json.dumps(out))


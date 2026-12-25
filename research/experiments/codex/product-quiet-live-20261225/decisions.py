"""Summarise the paired fixed-node trial before interpreting release timings."""
from resource_lane import pin
from build import R,read,verify,sha,persist,JUDGE,SF_SHA
from judge import choices,validate
from play import board


def analyse():
    pin(10)
    import numpy as np
    assert __debug__
    lock=verify()
    d=read(R/'judgements.json')
    m=d['meta']
    assert m['lock']==lock and m['nodes']==JUDGE and m['teacher']==SF_SHA
    assert all(sha(R/k)==v for k,v in m['inputs'].items())
    assert m['options']==dict(Threads=1,Hash=32,UCI_ShowWDL=True)
    grade={}
    for (i,t,u,v),row in zip(choices(),d['rows'],strict=True):
        assert row['slot']==i and t['id']==row['id'] and sorted(row['grades'])==sorted([u,v])
        b=board(t)
        result=[validate(b,a,row['grades'][a]) for a in (u,v)]
        grade[i]=[dict(cp=g['cp'],depth=g['depth'],expect=(g['wdl'][0]+.5*g['wdl'][1])/1000,
                       mate=g['mate']) for g in result]
    rows=[]
    for t,r in zip(read(R/'cases.json'),read(R/'cap_trial.json')['rows'],strict=True):
        i=t['slot']
        a,b=t['control'],r['result']
        assert r['id']==t['id']
        board(t).parse_uci(b['move'])
        rec=dict(slot=i,id=t['id'],pieces=t['pieces'],eco=t['eco'],changed=a['move']!=b['move'],
                 moves=[a['move'],b['move']],depth=[a['depth'],b['depth']],
                 last_complete=[k['iterations'][-1]['score_cp'] for k in (a,b)],
                 last_moves=[k['iterations'][-1]['move'] for k in (a,b)],
                 partial=[a['partial'],b['partial']],delta_cp=0,delta_expect=0.)
        assert rec['changed']==(i in grade)
        if i in grade:
            def clip(x):
                return max(-300,min(300,x['cp']))
            e,f=grade[i]
            rec.update(forced=grade[i],delta_cp=clip(f)-clip(e),delta_expect=f['expect']-e['expect'])
        rows.append(rec)
    assert len(rows)==328
    rng=np.random.default_rng(25122614)
    def summary(sel):
        n=len(sel)
        d=np.asarray([[r['delta_cp'],r['delta_expect'],r['depth'][1]-r['depth'][0]] for r in sel])
        boot=rng.multinomial(n,np.full(n,1/n),20000)@d/n
        s=dict(roots=n,changed=sum(r['changed'] for r in sel),partial=[sum(r['partial'][i] for r in sel) for i in (0,1)],
               completed_changed=sum(r['last_moves'][0]!=r['last_moves'][1] for r in sel))
        for j,k in enumerate(('cp','expected','depth')):
            delta=d[:,j]
            leave=(delta.sum()-delta)/(n-1)
            s[k]=dict(mean=delta.mean(),ci95=np.quantile(boot[:,j],[.025,.975]).tolist(),
                      median=np.median(delta),wins=int((delta>0).sum()),losses=int((delta<0).sum()),
                      leave_one_out=[leave.min(),leave.max()])
        s.update(large_losses=int((d[:,0]<=-40).sum()),large_gains=int((d[:,0]>=40).sum()))
        return s
    all_rows=summary(rows)
    extra={k:summary([r for r in rows if keep(r)]) for k,keep in (
        ('crowded',lambda r:21<=r['pieces']<=28),
        ('sparse',lambda r:r['pieces']<=12),
        ('first',lambda r:r['slot']<164),
        ('second',lambda r:r['slot']>=164))}
    good=(all_rows['cp']['mean']>=-2 and all_rows['expected']['mean']>=-.004
          and all_rows['large_losses']-all_rows['large_gains']<6)
    out=dict(source=sha(R/'decisions.py'),input=lock,records=sha(R/'judgements.json'),
             all=all_rows,groups=extra,screen_no_large_warning=bool(good),decisions=rows)
    persist(R/'decisions.json',out)
    print('no large warning',good,all_rows)
    print('cp subsets',{k:round(v['cp']['mean'],3) for k,v in extra.items()})


if __name__=='__main__':
    analyse()

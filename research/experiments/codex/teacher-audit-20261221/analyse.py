"""Recompute the frozen checks from the public numeric records alone."""
from paths import *
import csv
import numpy as np


def clip(v):
    return np.clip(v,-300,300)


def scale(cal):
    x=cal['raw']
    y=clip(cal['judge'])
    m=(abs(x)>=50)&(abs(x)<=900)
    assert m.sum()>5
    return float((x[m]*y[m]).sum()/(x[m]**2).sum()),int(m.sum())


def orientation(x,y):
    pred=np.sign(x)
    same=(x!=0)&(y!=0)
    return dict(n=int(same.sum()),correct=int(((x*y>0)&same).sum()),
                rate=float((x[same]*y[same]>0).mean()) if same.any() else None,
                tied=int((x==0).sum()))


def estimates(a,ii):
    # Conditional on this one frozen calibration fit. Resample the six held frames.
    # Enumerate all 6**6 equally likely ordered cluster draws.
    ids=np.unique(ii)
    assert len(ids)==6
    n=np.array([np.sum(ii==k) for k in ids])
    s=np.array([a[ii==k].sum() for k in ids])
    z=np.indices((6,)*6,dtype=np.int16).reshape(6,-1)
    draws=s[z].sum(axis=0)/n[z].sum(axis=0)
    return dict(mean=float(np.mean(a)),frames=(s/n).tolist(),positive=int((s>0).sum()),
                interval=np.quantile(draws,[.025,.975]).tolist())


def subset(v,m):
    return v[(v['pieces']>=m[0])&(v['pieces']<=m[1])]


def evaluate(train,test,factor):
    def data(v):
        p=clip(v['product'])
        a=clip(v['raw']*factor)
        return np.column_stack([np.ones(len(p)),p,a]),clip(v['judge'])
    x,y=data(train)
    z,target=data(test)
    base=np.linalg.lstsq(x[:,:2],y,rcond=None)[0]
    both=np.linalg.lstsq(x,y,rcond=None)[0]
    just=np.linalg.lstsq(x[:,[0,2]],y,rcond=None)[0]
    components=dict(raw_product=z[:,1],scaled_label=z[:,2],
                    label_only=clip(z[:,[0,2]]@just),product=clip(z[:,:2]@base),combined=clip(z@both))
    errors={k:abs(a-target) for k,a in components.items()}
    delta=errors['product']-errors['combined']
    def focus(m):
        v=test[m]
        out=dict(n=len(v))
        if len(v):
            out.update(mae={k:float(np.mean(a[m])) for k,a in errors.items()},
                       gain=float(delta[m].mean()),
                       raw_sign=orientation(v['raw'],v['judge']),
                       outcome_sign=orientation(v['outcome'],v['judge']),
                       product_sign=orientation(v['product'],v['judge']))
        return out
    buckets={'all':focus(np.ones(len(test),bool))}
    for k,s in enumerate(['white','black']):
        buckets[s]=focus(test['black']==k)
    for lo,hi in [(0,50),(51,100),(101,200),(201,300),(301,33000)]:
        v=abs(test['judge'])
        buckets[f'{lo}-{hi}']=focus((v>=lo)&(v<=hi))
    for i in range(1,12,2):
        buckets[f'window-{i}']=focus(test['i']==i)
    return dict(train=len(train),held=len(test),product=base.tolist(),combined=both.tolist(),
                label_only=just.tolist(),gain=estimates(delta,test['i']),groups=buckets)


def main():
    summary=read(ROOT/'panel_summary.json')
    log=read(ROOT/'judgement.json')
    scores=checked(ROOT/'scores.csv',log['scores'])
    with scores.open() as f:
        rows=list(csv.DictReader(f))
    assert len(rows)==summary['selected']==log['rows']
    assert len(set((v['arm'],v['i'],v['index']) for v in rows))==len(rows)
    assert all(int(x['nodes'])>=60000 or x['mate'] for x in rows)
    assert [int(r['row']) for r in rows]==list(range(len(rows)))
    out={}
    for a in ['original','t80']:
        cols=['i','pieces','black','raw','outcome','product','judge']
        v=np.array([tuple(int(r[c]) for c in cols) for r in rows if r['arm']==a],
                   dtype=[(c,'i8') for c in cols])
        train=v[v['i']%2==0]
        test=v[v['i']%2==1]
        factor,n=scale(train)
        report=dict(multiplier=factor,calibration_n=n,calibration_omitting_one_frame=[
            scale(train[train['i']!=i])[0] for i in range(0,12,2)],bands={})
        for band in [(21,28),(7,20),(29,32)]:
            r=evaluate(subset(train,band),subset(test,band),factor)
            report['bands'][f'{band[0]}-{band[1]}']=r
            print(a,band,r['held'],[round(b,3) for b in r['combined']],
                  round(r['gain']['mean'],3),[round(b,3) for b in r['gain']['interval']],
                  r['gain']['positive'])
        r=report['bands']['21-28']
        signs=all(r['groups'][colour][key]['rate']>.5 for colour in ['white','black']
                  for key in ['raw_sign','outcome_sign'])
        flags=dict(headers_and_legal=summary['probes']==sum(len(range(0,x['count'],487))
                       for x in summary['frames']),orientation=signs,count=r['held']>=400,
                   multiplier=factor>0,coefficient=r['combined'][2]>0,average=r['gain']['mean']>=1,
                   frames=r['gain']['positive']>=4)
        report.update(criteria=flags,passes=all(flags.values()))
        out[a]=report
        print('scale',factor,'pass',report['passes'],flush=True)
    put(ROOT/'results.json',out)


if __name__=='__main__':
    main()

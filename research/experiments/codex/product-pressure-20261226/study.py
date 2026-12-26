"""Fit the three prespecified models and retain predictions for independent replay."""
from pathlib import Path
import hashlib
import platform
import sys
import time
import ctypes
import features as ft
import panels as p
import numpy as np
import numba
import chess

R=p.R
SEED=26122605
DRAWS=20000
ARMS=('parent',)+ft.KINDS

def peak_mib():
    class PMC(ctypes.Structure):
        _fields_=[('cb',ctypes.c_ulong),('faults',ctypes.c_ulong)]+[(n,ctypes.c_size_t) for n in 'abcdefgh']
    z=PMC()
    z.cb=ctypes.sizeof(z)
    assert ctypes.windll.psapi.GetProcessMemoryInfo(ctypes.c_void_p(-1),ctypes.byref(z),z.cb)
    return round(z.a/1048576,1)

def assess(pred,target,groups,pc):
    assert len(pc)==len(groups)==len(target) and max(abs(target))<=300
    assert list(pred)==list(ARMS) and all(v.shape==target.shape for v in pred.values())
    assert all(np.isfinite(v).all() for v in pred.values())
    costs={k:(.5-.5*np.sign(v*target))*abs(target) for k,v in pred.items()}
    out={}
    for name,mask in [('all',pc>0),('7-20',pc<=20),('21-28',(pc>=21)&(pc<=28)),('29-32',pc>=29)]:
        if not mask.any():
            continue
        keys,ix=np.unique(groups[mask],return_inverse=True)
        n=len(keys)
        sizes=np.bincount(ix)
        summary=dict(n=int(mask.sum()),groups=n,keys=keys.tolist(),sizes=sizes.tolist())
        totals=np.stack([np.bincount(ix,weights=costs[k][mask]) for k in ARMS],axis=1)
        rng=np.random.default_rng(SEED)
        sims=[]
        for _ in range(DRAWS//1000):
            sample=rng.integers(n,size=(1000,n))
            sims.append(totals[sample].sum(1)/sizes[sample].sum(1)[:,None])
        score=np.concatenate(sims)
        for j,k in enumerate(ARMS):
            r=dict(cost=float(costs[k][mask].mean()),totals=totals[:,j].tolist(),gain={},
                   gap_mae=float(abs(target[mask]-pred[k][mask]).mean()))
            for i,ref in enumerate(ARMS[:j]):
                g=(costs[ref]-costs[k])[mask]
                ci=np.quantile(score[:,i]-score[:,j],[.025,.975])
                r['gain'][ref]=dict(mean=float(g.mean()),ci=ci.tolist(),better=int((g>0).sum()),
                    worse=int((g<0).sum()),changed=int((np.sign(pred[k][mask])!=np.sign(pred[ref][mask])).sum()),
                    positive_groups=int((totals[:,i]>totals[:,j]).sum()))
            summary[k]=r
        out[name]=summary
    return out

def criteria(z):
    def gain(a,b,c='placement',d='all'):
        return float(z[a][d][b]['gain'][c]['mean'])
    def rules(k):
        cheap=k=='short'
        s=dict(archive=gain('archive',k)>=(.20 if cheap else .40),
               lower=z['archive']['all'][k]['gain']['placement']['ci'][0]>0,
               middle=gain('archive',k,d='21-28')>0,
               high=gain('500k',k)>=(-.30 if cheap else 0),
               historical_control=(gain('primary',k)>0 if cheap else gain('primary',k)>=.10),
               historical_parent=gain('primary',k,'parent')>=(.25 if cheap else .30))
        if not cheap:
            s['incremental']=gain('archive',k,'short')>=.15
        return dict(checks=s,price_implementation=all(s.values()))
    return {k:rules(k) for k in ('short','full')}

def checks(a):
    import audit
    probes={}
    for name,rows,step in [('train',a['train'],3027),('regrade',a['ev'][:3072],7),
                           ('archive',a['ev'][3072:],301),('historical',a['played'],24)]:
        sample=np.ascontiguousarray(rows.reshape(-1,2,36)[::step]).reshape(-1,36)
        probes[name]=audit.verify_features(sample)
    dense=audit.verify_solver(a['ev'][:256],a['start'][:128])
    d=dict(witness=probes,numerical=dense,inputs=p.q.pins.copy(),
           historical_by_root_colour_white_black=a['colours'],oracle=837+len(a['ev'])+len(a['played']),
           versions=dict(python=platform.python_version(),numpy=np.__version__,chess=chess.__version__,
                         numba=numba.__version__,os=platform.system()))
    return d

def compare_controls(a,d,ev,played,w):
    with np.load(p.C/'holdout.npz',allow_pickle=False) as old:
        diff=float(abs(old['placement']-ev['placement']).max())
        flips=int((np.sign(ev['placement'])!=np.sign(old['placement'])).sum())
    with np.load(p.C/'fit.npz',allow_pickle=False) as old:
        weight=float(abs(old['placement']-w['placement']).max())
    diff_game=float(abs(p.gap(a['games']['first_placement'])-played['placement']).max())
    assert max(diff,diff_game,weight)<.001 and flips==0,(diff,diff_game,weight,flips)
    for source in ('archive','500k','120k'):
        for sub,t in d[source].items():
            for k in ('parent','placement'):
                assert t[k]['cost']==a['old']['analysis'][source][sub][k]['cost']
    for name,sub,k in [('primary','all','primary'),('primary','21-28','mid_quiet'),
                       ('eligible','all','eligible'),('quiet_deep','all','quiet_deep')]:
        for arm in ('parent','placement'):
            assert d[name][sub][arm]['cost']==a['corrected']['results'][k][arm]['cost']
    return dict(max_gap_error=diff,max_game_error=diff_game,max_coef_error=weight,sign_flips=flips)

def fit(a):
    prior=p.parent(a['net'],a['train'])
    digest=hashlib.sha256(prior).hexdigest()
    assert digest==a['old']['train_sha256']
    parent=p.gap(prior)
    target=p.gap(a['train'][:,32]).clip(-300,300)-parent
    ev={'parent':a['start']}
    played={'parent':a['prior']}
    w={}
    d=dict(train_digest=digest,models={},seed=SEED,draws=DRAWS,ridge=ft.RIDGE)
    for k in ft.KINDS:
        x,train=ft.design(a['train'],parent,k)
        w[k],solver=ft.solve(x,target)
        if k=='placement':
            # Keep the exact archived control for scoring. Independently refit
            # it and require every choice to agree, including exact ties.
            with np.load(p.C/'fit.npz',allow_pickle=False) as old:
                fixed=old['placement']
            rhs,_=ft.precondition(*x,target)
            err=float(np.linalg.norm(ft.normal(*x,fixed)-rhs)/np.linalg.norm(rhs))
            assert err<2.e-6 and np.isfinite(fixed).all()
            solver['control_residual']=err
            solver['control_max_refit_coef_error']=float(abs(fixed-w[k]).max())
            for name,base in [('ev',a['start']),('played',a['prior'])]:
                b,_=ft.design(a[name],base,k)
                fitted=base+ft.predict(*b,w[k])
                locked=base+ft.predict(*b,fixed)
                assert np.array_equal(np.sign(fitted),np.sign(locked))
                solver[name+'_max_refit_prediction_error']=float(abs(fitted-locked).max())
            w[k]=fixed
        del x
        check={}
        for name,y,base in [('ev',ev,a['start']),('played',played,a['prior'])]:
            block,check[name]=ft.design(a[name],base,k)
            y[k]=base+ft.predict(*block,w[k])
            del block
        d['models'][k]=dict(training=train,solver=solver,tests=check)
        print(k,solver,peak_mib(),flush=True)
    d['analysis']=out={}
    panels={'ev':ev,'played':played}
    for tag,j,idx,target,groups,pc in p.panels(a):
        out[tag]=assess({k:v[idx] for k,v in panels[j].items()},target,groups,pc)
        print(tag,out[tag]['all']['n'],[round(out[tag]['all'][s]['cost'],4) for s in ARMS],flush=True)
    d['controls']=compare_controls(a,out,ev,played,w)
    d['decision']=criteria(out)
    predictions={j+'_'+k:x for j,z in panels.items() for k,x in z.items()}
    d['outputs']={}
    for name,values in [('predictions.npz',predictions),('weights.npz',w)]:
        with (R/name).open('xb') as f:
            np.savez_compressed(f,**values)
        d['outputs'][name]=p.sha(R/name)
    return d

if __name__=='__main__':
    assert __debug__ and sys.version_info[:3]==(3,14,2)
    assert np.__version__=='2.4.3' and chess.__version__=='1.11.2' and numba.__version__=='0.64.0'
    action,=sys.argv[1:]
    assert action in ('check','fit') and not (R/'result.json').exists()
    start=time.monotonic()
    t=time.process_time()
    a=p.inputs()
    verification=checks(a)
    if action=='check':
        p.output('check.json',verification)
        print('Pinned controls and feature witnesses checked',verification['oracle'],peak_mib())
    else:
        assert verification==p.read(R/'check.json')
        d=fit(a)
        d.update(check=p.sha(R/'check.json'),elapsed_s=time.monotonic()-start,cpu_s=time.process_time()-t,
                 peak_mib=peak_mib())
        p.output('result.json',d)
        print(d['decision'],round(d['elapsed_s'],1),'s',d['peak_mib'],'MiB')

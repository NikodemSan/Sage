"""Group-by-game bootstrap, predeclared robust fit, out-of-game prediction."""
import os
os.environ.update(OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',MKL_NUM_THREADS='1')
import numpy as np
import json
from prepare import R,D,sha,jsonfile,lines,save
from replay import confirm
confirm()
allrows=[]
for i in range(6):
    head,*rows=lines(R/f'queries-{i}.jsonl')
    assert head['lane']==i and head['affinity']==2*i and len(rows)==20
    allrows.extend(rows)
allrows.sort(key=lambda q:(q['group'],q['i']))
for orig,t in zip(jsonfile(R/'roots.json'),allrows,strict=True):
    assert all(v==t[k] for k,v in orig.items() if k!='events')
    for o,c in zip(orig['events'],t['events'],strict=True):assert all(c[k]==v for k,v in o.items())
    for j,c in enumerate(t['events']):
        c['i']=t['i']
        c['j']=j
sample={a:[c for t in allrows if t['group']==a for c in t['events']] for a in ('A','B')}
assert len(sample['A'])==1536 and len(sample['B'])==1084
features=['deployed_pawn','faster_pawn','all_nonpawn','own_nonpawn','opposing_nonpawn','previous_xor','last_two_xor']
def data(key):
    rows=sample[key]
    x=np.array([c['features_q8'] for c in rows],float)/256.0
    return x,*[np.array([c[k] for c in rows]) for k in ('i','raw','stand','beta','30000','120000')]
stuff={k:data(k) for k in sample}
def fit(mask,n):
    # Nonnegative ridge-Huber. IRLS with each quadratic solved to the KKT condition by coordinate descent.
    x,idx,raw,stand,beta,s30,s120=stuff['A']
    mask=mask & (np.abs(s120)<=300)
    x=x[mask,:n]
    y=(s120-raw)[mask]
    b=np.zeros(n)
    for j in range(100):
        prev=b.copy()
        w=np.minimum(1.0,50.0/np.maximum(1e-6,abs(y-x@b)))
        h=x.T@(w[:,None]*x)+len(x)*100*np.eye(n)
        f=x.T@(w*y)
        for inner in range(200):
            old=b.copy()
            for t in range(n):
                b[t]=max(0.,b[t]+(f[t]-h[t]@b)/h[t,t])
            if np.max(abs(b-old))<1e-12:break
        if np.max(abs(b-prev))<1e-10:break
    grad=x.T@np.clip(x@b-y,-50,50)/len(x)+100*b
    assert max(abs(np.minimum(b,grad)))<1e-6
    return b
def predict():
    a,idx,raw,*_=stuff['A']
    b=stuff['B'][0]
    preds={k:dict(raw=v[2],stand=v[3]) for k,v in stuff.items()}
    coefs={}
    for name,n in (('pawn',2),('full',7)):
        cf=np.zeros_like(raw)
        coefs[name]=dict(folds=[])
        for f in range(6):
            held=idx%6==f
            coeff=fit(~held,n)
            cf[held]=raw[held]+np.clip(np.rint(a[held,:n]@coeff),-64,64).astype(int)
            coefs[name]['folds'].append(coeff.tolist())
        coeff=fit(idx>=0,n)
        coefs[name]['allA']=coeff.tolist()
        preds['A'][name]=cf
        preds['B'][name]=stuff['B'][2]+np.clip(np.rint(b[:,:n]@coeff),-64,64).astype(int)
    return preds,coefs
preds,coeffs=predict()
rng=np.random.default_rng(181215)
draws={key:rng.multinomial(n,np.full(n,1.0/n),size=20000).astype(float) for key,n in [('A',48),('B',72)]}
def summarize(key,idx,mask,m):
    d=draws[key]
    n=d.shape[1]
    count=np.bincount(idx[mask],minlength=n)
    total=d@count
    assert np.all(total>0)
    out=dict(n=int(sum(mask)),games=int(sum(count>0)),values={})
    for name,arr in m.items():
        out['values'][name]=float(np.mean(arr[mask]))
    for pair in (('full','stand'),('full','raw'),('full','pawn'),('pawn','stand'),('raw','stand')):
        a,b=pair
        x=(m[a].astype(float)-m[b])[mask]
        delta=d@np.bincount(idx[mask],weights=x,minlength=n)/total
        out['-'.join(pair)]=[float(x.mean()),*np.quantile(delta,[.025,.975]).tolist()]
    return out
out=dict(features=features,models=coeffs,verified_roots=len(allrows),nodes=sum(t['nodes'] for t in allrows),
         eligible_updates=sum(t['eligible_updates'] for t in allrows),ticks={},metrics={})
for key in sample:
    x,idx,raw,stand,beta,s30,s120=stuff[key]
    pred=preds[key]
    out['ticks'][key]=dict(covered_fraction=(x!=0).mean(0).tolist(),sd=x.std(0).tolist(),
                           mean=np.mean(x,axis=0).tolist(),mean_abs_shift={k:float(abs(v-raw).mean()) for k,v in pred.items()})
    for i,c in enumerate(sample[key]):
        c['predictions']={k:int(v[i]) for k,v in pred.items()}
    for cap,sf in [('30',s30),('120',s120)]:
        inband=abs(sf)<=300
        d=out['metrics'][key+cap]={}
        d['mae']=summarize(key,idx,inband,{k:abs(v-sf) for k,v in pred.items()})
        d['clip500']=summarize(key,idx,idx>=0,{k:abs(v.clip(-500,500)-sf.clip(-500,500)) for k,v in pred.items()})
        d['threshold_error_pct']=summarize(key,idx,inband,{k:100*((v>=beta)!=(sf>=beta)) for k,v in pred.items()})
        if key=='A':
            assert (idx[::2]==idx[1::2]).all()
            gap=sf[::2]-sf[1::2]
            def regret(v):
                return abs(gap)*.5*(1-np.sign(gap)*np.sign(v[::2]-v[1::2]))
            d['sibling_regret']=summarize(key,idx[::2],inband[::2]&inband[1::2],{k:regret(v) for k,v in pred.items()})
        else:
            for st in ['carried','random']:
                sel=inband & np.array([c['stratum']==st for c in sample[key]])
                d['mae_'+st]=summarize(key,idx,sel,{k:abs(v-sf) for k,v in pred.items()})
        print(key+cap,'MAE',d['mae']['n'],{k:round(v,3) for k,v in d['mae']['values'].items()},
              'full-stand',np.round(d['mae']['full-stand'],3),'threshold err delta',np.round(d['threshold_error_pct']['full-stand'],3))
m=out['metrics']
b=m['B120']
gate=dict(Bgain=b['mae']['full-stand'][0]<=-1, Binterval=b['mae']['full-stand'][2]<0,
          B30=m['B30']['mae']['full-stand'][0]<0, Araw=m['A120']['mae']['full-raw'][0]<0,
          Bthreshold=b['threshold_error_pct']['full-stand'][0]<=1.0)
out.update(gate=gate,advance=all(gate.values()))
print('coefficients',coeffs['full']['allA'],'gate',gate)
save('predictions.json',sample)
save('summary.json',out)
save('sha256.json',{p.relative_to(R).as_posix():sha(p) for p in sorted(R.rglob('*')) if p.is_file() and p.suffix in {'.md','.json','.jsonl','.npz','.py','.log'}})


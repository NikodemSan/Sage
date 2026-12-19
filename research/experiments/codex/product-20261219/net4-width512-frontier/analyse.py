import json,os,hashlib
os.environ['OPENBLAS_NUM_THREADS']='1'
import numpy as np,chess
from labels import R,fens
fs=fens()
tr=json.loads((R/'trace.json').read_bytes())
scores=json.loads((R/'scores.json').read_bytes())
pairs=[p for r in tr for p in r['pairs']]
roots=np.array([r['i'] for r in tr for p in r['pairs']])
assert len(pairs)==768 and len(set(fs[48:]))==1536
x={k:np.array(v[48:]).reshape(-1,2) for k,v in scores.items()}
def child(key):return np.array([[c[key] for c in p['children']] for p in pairs])
x['stand']=child('stand')
assert (x['512']==child('raw')).all()
def load(n):
    a=sorted([json.loads(line) for k in range(6) for line in (R/f'sf{n}-{k}.jsonl').read_text().splitlines()],key=lambda r:r['i'])
    assert [r['i'] for r in a]==list(range(len(fs))) and [r['fen'] for r in a]==fs
    assert all(not r['mate'] and r['nodes']>=n or r['mate'] for r in a)
    return np.array([r['cp'] for r in a])
s1,s2=load(30000),load(120000)
y1=s1[48:].reshape(-1,2)
y2=s2[48:].reshape(-1,2)
d=lambda a:a[:,0]-a[:,1]
inside=lambda y:np.max(abs(y),axis=1)<=300
def wrong(v,y):return (1-np.sign(d(v)*d(y)))/2
def cost(v,y):return abs(d(y))*wrong(v,y)
weights=np.random.default_rng(171226).multinomial(48,np.ones(48)/48,size=20000)
def measure(w,m):
    cnt=np.bincount(roots[m],minlength=48)
    num=np.bincount(roots[m],weights=w[m],minlength=48)
    bot=weights@cnt
    return np.round([w[m].mean(),*np.percentile((weights@num)[bot>0]/bot[bot>0],[2.5,97.5])],3).tolist()
def metrics(y,m,clip=False):
    out={'pairs':int(m.sum()),'roots':int(len(set(roots[m]))),'avg_gap':float(abs(d(y))[m].mean()),'models':{}}
    vx={k:v.clip(-300,300) if clip else v for k,v in x.items()}
    for k,v in vx.items():
        z=vx['512']
        reg=cost(v,y)
        ed=abs(d(v)-d(y))
        ea=abs(v-y).mean(axis=1)
        out['models'][k]=dict(mae=measure(ea,m),delta_mae=measure(ea-abs(z-y).mean(axis=1),m),
            diff_mae=measure(ed,m),delta_diff=measure(ed-abs(d(z)-d(y)),m),
            regret=measure(reg,m),delta=measure(reg-cost(z,y),m),wrong=measure(wrong(v,y),m&(d(y)!=0)),
            strict_miss=int(((d(y)*d(v)<0)&m).sum()),tie=int(((d(v)==0)&m).sum()),
            changed=int(((np.sign(d(v))!=np.sign(d(z)))&m).sum()),
            fixed=int(((reg<cost(z,y))&m).sum()),lost=int(((reg>cost(z,y))&m).sum()))
    return out
stable=inside(y1)&inside(y2)&(d(y1)*d(y2)>0)
big=stable&(abs(d(y1))>=40)&(abs(d(y2))>=40)
report={}
for name,y,m in [('30k',y1,inside(y1)),('120k',y2,inside(y2)),('clipped30',y1.clip(-300,300),np.ones(len(y1),bool)),('clipped120',y2.clip(-300,300),np.ones(len(y1),bool)),('stable',y2,stable),('big',y2,big)]:
    r=report[name]=metrics(y,m,name.startswith('clipped'))
    print(name,r['pairs'],r['roots'],round(r['avg_gap'],1))
    for k,a in r['models'].items():
        if name in ['30k','120k'] or k in ['512','Joint','K11']:
            print(k,*[a[t][0] for t in ['mae','diff_mae','regret','wrong']],a['delta'],a['fixed'],a['lost'])
    miss=(d(x['512'])*d(y)<0)&m
    common=miss.copy()
    for k in ('512','Joint','K11'):common &= d(x[k])*d(y)<0
    allmiss=common.copy()
    for k in scores:allmiss &= d(x[k])*d(y)<0
    r['overlap']=[int(mm.sum()) for mm in [miss,common,allmiss]]
    r['costs']=[float(cost(x['512'],y)[mm].sum()) for mm in [miss,common,allmiss]]
    print(r['overlap'],r['costs'])
for tag,s in [('roots30',s1[:48]),('roots120',s2[:48])]:
    report[tag]={k:round(float(abs(s-np.array(v[:48]))[abs(s)<=300].mean()),2) for k,v in scores.items()}
    print(tag,report[tag])
both=inside(y1)&inside(y2)
report['other']=dict(eligible=sum(r['eligible'] for r in tr),nodes=sum(r['nodes'] for r in tr),parents=sum(r['parents'] for r in tr),
   both=int(both.sum()),flips=int((both&(d(y1)*d(y2)<0)).sum()),label_cost=measure(cost(y1,y2),both),label_diff=measure(abs(d(y1)-d(y2)),both),
   paths=len(set(tuple(p['path']) for p in pairs)),medianPly=float(np.median([len(p['path'])+1 for p in pairs])),
   pc21=sum(len(chess.Board(p['fen']).piece_map())>=21 for p in pairs))
print(report['other'])
(R/'metrics.json').write_text(json.dumps(report,indent=2))
(R/'examples.json').write_text(json.dumps([dict(root=int(roots[i]),pair=pairs[i],sf30=y1[i].tolist(),sf120=y2[i].tolist(),
    models={k:v[i].tolist() for k,v in x.items()}) for i in np.argsort(-abs(d(y2))) if big[i] and d(x['512'])[i]*d(y2)[i]<0],indent=1))
(R/'sha256.json').write_text(json.dumps({p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in R.iterdir() if p.suffix in ('.py','.json','.jsonl','.md') and p.name!='sha256.json'},indent=2))

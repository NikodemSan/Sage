from features import *
F=D/'net4-width512-frontier'
I=D/'net4-width512-influence'
w=dict(np.load('probes.npz'))
stats={'train':int(np.load('stats.npz')['n'])}
def assess(X,V,half=None):
    def scale(v):
        if half is None:return v
        a=v*V[:,1]//256
        return a-a*half//212
    raw=V[:,0]
    return {'512':scale(raw),**{k:scale(raw+np.rint(X[:,:len(q)]@q).astype(int)) for k,q in w.items()}}
def metrics(name,d,groups=None):
    out={k:round(float(v.mean()),5) for k,v in d.items()}
    out['n']=len(d['att'])
    if groups is not None:
        u,ids=np.unique(groups,return_inverse=True)
        idx=np.random.default_rng(12784).multinomial(len(u),np.ones(len(u))/len(u),size=10000)
        for ref in ('512','psq'):
            delta=d['att']-d[ref]
            vals=(idx@np.bincount(ids,weights=delta))/(idx@np.bincount(ids))
            out['att_minus_'+ref]=np.round([delta.mean(),*np.percentile(vals,[2.5,97.5])],4).tolist()
    stats[name]=out
    print(name,out,flush=True)
def pred(fens,raw):
    x,v=check(fens)
    a=assess(x,v,np.array([chess.Board(f).halfmove_clock for f in fens]))
    assert np.array_equal(a['512'],raw),np.where(a['512']!=raw)[0][:8]
    return a
def sf(d,tag):
    return sorted([json.loads(l) for p in d.glob(tag+'-*.jsonl') for l in p.read_text().splitlines()],key=lambda a:a['i'])
G=read(W/'test.json')
raw=read(W/'fast/run-4/verified.json')['scores']['h512_812m']['per_row']
a=pred([r['fen'] for r in G],raw)
y=np.array([r['cp'] for r in G])
metrics('games',{k:abs(x-y) for k,x in a.items()},np.array([str((r['source'],r['cpu'],r['game'])) for r in G]))
T=read(F/'trace.json')
C=[c for r in T for p in r['pairs'] for c in p['children']]
ids=np.array([r['i'] for r in T for p in r['pairs']])
a=pred([c['fen'] for c in C],[c['raw'] for c in C])
for n in [120000,30000]:
    labels=sf(F,'sf'+str(n))[48:]
    assert [r['fen'] for r in labels]==[c['fen'] for c in C]
    y=np.array([r['cp'] for r in labels]).reshape(-1,2)
    m=(abs(y)<=300).all(1)
    dy=(y[:,0]-y[:,1])[m]
    dx={k:(v[::2]-v[1::2])[m] for k,v in a.items()}
    metrics('gap'+str(n),{k:abs(v-dy) for k,v in dx.items()},ids[m])
    metrics('regret'+str(n),{k:abs(dy)*(1-np.sign(v*dy))*.5 for k,v in dx.items()},ids[m])
E=read(I/'rows.json')
L=sf(I,'sf')
assert all(r['s120']==l['120000']['cp'] and r['n']==l['i'] for r,l in zip(E,L,strict=True))
raw=np.array([r['raw'] for r in E])
a=pred([l['fen'] for l in L],raw)
beta=np.array([r['beta'] for r in E])
stand=np.array([r['stand'] for r in E])
truth=np.array([r['s120'] for r in E])
ids=np.array([r['i'] for r in E])
metrics('cut',{k:((stand+(v-raw)>=beta)!=(truth>=beta)).astype(float) for k,v in a.items()},ids)
metrics('near',{k:abs(v-truth) for k,v in a.items()},ids)
val=read(S/'data/manifest.json')['validation']
path=S/'data'/val['file']
assert sha(path)==val['sha256']
rows=np.fromfile(path,'<i2').reshape(-1,40)[:,4:].copy()
y=rows[:,32]*.32
pieces=(rows[:,:32]!=768).sum(1)
a=[]
for j in range(0,len(y),32768):
    a.append(assess(*features(rows[j:j+32768])))
a={k:np.concatenate([b[k] for b in a]) for k in a[0]}
for lo,hi in [(5,32),(5,8),(9,20),(21,32)]:
    m=(abs(y)<=400)&(pieces>=lo)&(pieces<=hi)
    metrics('val'+str(lo)+'-'+str(hi),{k:abs(x[m]-y[m]) for k,x in a.items()})
metrics('val_all',{k:abs(x-y) for k,x in a.items()})
(R/'metrics.json').write_text(json.dumps(stats,indent=1))


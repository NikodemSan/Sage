from scores import *
import collections
rng=np.random.default_rng(191201)
def ci(values,clusters):
    values=np.array(values,dtype=float)
    keys,idx=np.unique(clusters,return_inverse=True)
    n=len(keys)
    assert len(idx)==len(values) and len(values)
    counts=np.bincount(idx)
    if values.ndim==1:values=values[:,None]
    arr=np.zeros((n,values.shape[1]))
    np.add.at(arr,idx,values)
    dst=[]
    for _ in range(20):
        j=rng.integers(n,size=(1000,n))
        w=np.bincount((j+np.arange(1000)[:,None]*n).ravel(),minlength=n*1000).reshape(1000,n)
        dst.append((w@arr)/(w@counts)[:,None])
    q=np.percentile(np.vstack(dst),[2.5,97.5],axis=0)
    return np.round(np.vstack([values.mean(axis=0),q]).T,4).tolist()
def gap(x):return x[:,0]-x[:,1]
def error(g,y):return (1-np.sign(g*y))*abs(y)*0.5
def front(engine):
    rows=read(F/'trace.json')
    pairs=[p for r in rows for p in r['pairs']]
    groups=np.array([r['i'] for r in rows for p in r['pairs']])
    fs=[c['fen'] for p in pairs for c in p['children']]
    assert len(set(fs))==len(fs)==1536 and len(set(groups))==48
    def grade(cap):
        a=sorted([json.loads(line) for k in range(6) for line in (F/f'sf{cap}-{k}.jsonl').read_text().splitlines()],key=lambda y:y['i'])[48:]
        assert [r['fen'] for r in a]==fs
        return np.array([r['cp'] for r in a]).reshape(-1,2)
    a,b=grade(30000),grade(120000)
    old,prod=(np.array([engine.both(f)[k] for f in fs]).reshape(-1,2) for k in MODELS)
    beta=np.array([[c['beta'] for c in p['children']] for p in pairs])
    assert old.ravel().tolist()==read(F/'scores.json')['512'][48:]==[c['raw'] for p in pairs for c in p['children']]
    out={}
    for key,y in [('30k',a),('120k',b)]:
        valid=np.max(np.abs(y),axis=1)<=300
        assert valid.sum()==(588 if key=='30k' else 577)
        mae0=np.abs(old-y).mean(1)
        mae1=np.abs(prod-y).mean(1)
        reg0=error(gap(old),gap(y))
        reg1=error(gap(prod),gap(y))
        cutoff=lambda v:((v>=beta)!=(y>=beta))
        miss0=cutoff(old)
        miss1=cutoff(prod)
        big=np.abs(y-beta)>=50
        metrics={'mae_old':mae0,'mae_product':mae1,'mae_gain':mae0-mae1,
            'regret_old':reg0,'regret_product':reg1,'regret_gain':reg0-reg1,
            'difference_gain':abs(gap(old)-gap(y))-abs(gap(prod)-gap(y)),
            'threshold_err_old':miss0.mean(1),'threshold_err_product':miss1.mean(1),
            'threshold_err_gain':miss0.mean(1)-miss1.mean(1)}
        obs=ci(np.column_stack(list(metrics.values()))[valid],groups[valid])
        out[key]=dict(n=int(valid.sum()),pairs_graded_twice=int(((np.max(np.abs(a),1)<=300)&(np.max(np.abs(b),1)<=300)).sum()),
            measures=dict(zip(metrics,obs)),better=int(((reg0>reg1)&valid).sum()),worse=int(((reg1>reg0)&valid).sum()),
            costly_wrong_side_50cp=[int((m&big)[valid].sum()) for m in (miss0,miss1)],
            n_costly=int(big[valid].sum()))
    save('frontier.json',dict(group=groups.tolist(),fen=fs,beta=beta.tolist(),old=old.tolist(),product=prod.tolist(),sf30=a.tolist(),sf120=b.tolist()))
    return out

def position(b,m,grade,engine):
    b=b.copy(stack=False)
    first=b.parse_uci(m)
    quiet=not(b.is_check() or first.promotion or b.is_capture(first))
    b.push(first)
    assert b.is_valid()
    fs=[b.fen()]
    quiet=quiet and not b.is_check() and b.occupied.bit_count()>=7
    pv=grade['pv']
    assert pv[0]==m
    if len(pv)>1:
        reply=b.parse_uci(pv[1])
        quiet=quiet and not(reply.promotion or b.is_capture(reply))
        b.push(reply)
        fs.append(b.fen())
    else:quiet=False
    return dict(m=m,first_two=pv[:2],quiet=quiet,fen=fs,
                ev=[engine.both(f) if chess.Board(f).occupied.bit_count()>=7 else None for f in fs])

def roots(engine):
    summary=read(C/'summary.json')
    stable={r['i']:r for r in summary['B']['stable']}
    deep={r['i']:r for r in read(C/'deep.json')}
    sample=read(S)['cases']
    q=read(C/'screen.json')
    assert len(q)==len(sample)==len(set(r['game'] for r in sample))==720 and len(stable)==12
    out=[]
    for j,(a,g) in enumerate(zip(q,sample,strict=True)):
        assert j==a['i']==g['id']
        m,r=a['m']['B'],a['m']['R']
        if m==r:continue
        b=chess.Board(a['fen'])
        assert b.is_valid() and b.occupied.bit_count()==a['pieces']
        if j in stable:assert a['loss']['B']==stable[j]['screen'] and deep[j]['loss']['B']==stable[j]['deep']
        u,v=[position(b,k,a['prior'][k],engine) for k in (m,r)]
        d=dict(i=j,game=g['game'],fen=b.fen(),pieces=a['pieces'],crowded=a['pieces']>=21,sage=u,ref=v,
               stable=j in stable,quiet=u['quiet'] and v['quiet'],cp=a['loss']['B'][0],ev=a['loss']['B'][1],deep=stable.get(j))
        for k in (0,1):
            d['ply'+str(k+1)]=None
            if any(len(f['ev'])<=k or f['ev'][k] is None for f in (u,v)):continue
            d['ply'+str(k+1)]={name:(1-2*k)*(u['ev'][k][name]-v['ev'][k][name]) for name in MODELS}
        out.append(d)
    assert len(out)==len({a['game'] for a in out}) and sum(o['cp'] for o in out)==1821
    save('choices.json',out)
    stats={}
    for key,fn in [('all',lambda d:True),('quiet',lambda d:d['quiet']),('crowded_quiet',lambda d:d['quiet'] and d['crowded']),
                   ('other',lambda d:not d['quiet']),('stable',lambda d:d['stable'])]:
        items=[d for d in out if fn(d)]
        s=dict(count=len(items),total_cp=sum(d['cp'] for d in items),positive_cp=sum(max(0,d['cp']) for d in items),
               small_or_better=sum(d['cp']<=0 for d in items),stable=sum(d['stable'] for d in items),
               stable_cp=sum(d['deep']['deep'][0] for d in items if d['stable']))
        for ply in ('ply1','ply2'):
            keep=[d for d in items if d[ply] is not None]
            if not keep:continue
            y=np.array([d['cp'] for d in keep])
            w=np.array([d['ev'] for d in keep])
            v,p=[np.array([d[ply][k] for d in keep]) for k in MODELS]
            r0=error(v,y);r1=error(p,y)
            improve=np.sign(p)-np.sign(v)
            metrics={'old_regret':r0,'product_regret':r1,'gain':r0-r1,'difference_gain':abs(v-y)-abs(p-y),
                     'wdl_gain':0.5*improve*w,'old_over_chosen':(1+np.sign(v))*y/2,'product_over_chosen':(1+np.sign(p))*y/2}
            s[ply]=dict(eligible=len(keep),better=int((r0>r1).sum()),worse=int((r1>r0).sum()),both_wrong=int(((v*y<0)&(p*y<0)).sum()),
                      strict_positive=[int((g>0).sum()) for g in (v,p)],tie=[int((g==0).sum()) for g in (v,p)],
                      measures=dict(zip(metrics,ci(np.column_stack(list(metrics.values())),[d['game'] for d in keep]))))
        stats[key]=s
    return stats

def main():
    st=time.process_time()
    inp=inputs()
    engine=Deployed()
    verified=engine.verify()
    f=front(engine)
    r=roots(engine)
    assert inputs()==inp
    print(json.dumps(dict(front=f['120k'],quiet=r['quiet'],known=r['stable'])))
    specs={p.name:sha(p) for p in (R/'scores.py',R/'compare.py',R/'PLAN.md',R/'choices.json',R/'frontier.json')}
    save('result.json',dict(environment=dict(python=sys.version.split()[0],chess=chess.__version__,numpy=np.__version__,machine=platform.machine()),
         inputs=inp,files=specs,parity=verified,cpu_time_s=time.process_time()-st,scored=len(engine.cache),frontier=f,choices=r))
if __name__=='__main__':main()


from run import *
import numpy as np
from collections import Counter
def lines(p):return [json.loads(l) for l in (R/p).read_text().splitlines()]
def describe():
    ref=check()
    plan=json.loads((R/'plan.json').read_bytes())
    for f,h in plan['hashes'].items():assert sha(R/f)==h
    assert plan['schedule']==list(jobs())
    head=lines('timed.jsonl')
    imports=head[:6];rows=head[6:]
    assert len(rows)==576
    for h,req in zip(imports,plan['schedule'][:6]):
        assert h['warm']['result']==ref[0] and h['meta']['sha']==sha(R/req['arm']/'weights.npz')
    cores=Counter()
    ns=np.zeros((2,48,6))
    for task,r in zip(plan['schedule'],rows,strict=True):
        assert task==r['req'] and task['arm']==r['arm']
        i=task['i']
        assert r['result']==ref[i] and r['ns']>0
        cores[r['arm'],i,task['cpu']]+=1
        ns[int(r['arm']=='k11'),i,task['rep']]=r['ns']
    assert len(cores)==192 and set(cores.values())=={3} and ns.min()>0
    nodes=np.array([r['nodes'] for r in ref])
    mat=np.array([sum(ch.isalpha() for ch in x['fen'].split()[0]) for x in ref])
    c=[]
    parity={}
    for arm in ('counter8','counter11'):
        h,*samples=lines(arm+'-verified.jsonl')
        parity[arm]=h
        c.append([s['count'] for s in samples])
    counts=np.array(c)
    assert (counts[0,:,0]==counts[1,:,0]).all()
    assert (counts[0,:,1]<=counts[1,:,1]).all()
    assert (counts[0,:,11:]==0).all() and (counts[1,:,11:].sum(0)>0).all()
    ix=np.arange(48)
    def section(ids):
        t=ns[:,ids,:].sum(2)
        times=t.sum(1)
        total=int(nodes[ids].sum())*6
        draw=np.random.default_rng(16122611).integers(0,len(ids),size=(20000,len(ids)))
        def loss(a):return 100*(1-a[0]/a[1])
        bs=loss(t[:,draw].sum(2))
        cnt=counts[:,ids,:].sum(1)
        return dict(roots=len(ids),nodes_per_arm=total,seconds=(times/1e9).tolist(),
                    nps=np.rint(total*1e9/times).astype(int).tolist(),loss_pct=loss(times),
                    interval95=np.quantile(bs,[.025,.975]).tolist(),
                    slower_roots=int((t[0]<t[1]).sum()),median_root_loss=float(np.median(loss(t))),
                    per_pass=loss(ns[:,ids,:].sum(1)).tolist(),ensure_calls=int(cnt[0,0]),
                    rebuilds=cnt[:,1].tolist(),piece_rows=cnt[:,2].tolist(),
                    per_region=cnt[:,3:].tolist(),pct_calls_rebuilt=(100*cnt[:,1]/cnt[:,0]).tolist())
    stats={k:section(indices) for k,indices in [('combined',ix),('original',ix[:24]),('early',ix[24:]),
            ('21plus',ix[mat>=21]),('9to20',ix[mat<=20])]}
    return dict(timed_sha256=sha(R/'timed.jsonl'),plan_sha256=sha(R/'plan.json'),parity=parity,
                order=['k8','k11'],load=[a['meta'] for a in imports],sizes=[(R/k/'weights.npz').stat().st_size for k in ('k8','k11')],metrics=stats)
if __name__=='__main__':
    result=describe()
    f=R/'SUMMARY.json'
    if f.exists():assert json.loads(f.read_bytes())==result
    else:
        with f.open('x') as stream:json.dump(result,stream,indent=2)
    for k,x in result['metrics'].items():
        print(k,x['roots'],x['nps'],round(x['loss_pct'],3),np.round(x['interval95'],3),x['slower_roots'],x['rebuilds'])
    print('per pass',np.round(result['metrics']['combined']['per_pass'],3))
    print('loads',[round(x['load_s'],2) for x in result['load']],result['sizes'])

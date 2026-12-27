"""Verify saved move costs and independently reconstruct integer scores on a broad sample."""
from pathlib import Path
import json,hashlib,sys,os
for k in ('MKL_NUM_THREADS','NUMBA_NUM_THREADS','OPENBLAS_NUM_THREADS','OMP_NUM_THREADS'):os.environ[k]='1'
import numpy as np
R=Path(__file__).resolve().parent
D=R.parent
F=D/'net4-product-dense-fit'
W=F/'fast/run-4'
Q=D/'net4-product-review14'
P=D/'net4-product1024/fast/run-4'
T=D/'net4-product-transfer'
read=lambda p:json.loads(p.read_bytes())
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
SEED=27122601

def independent(z,rows):
    """Read original, unpacked weights. No engine indexing, products or packing."""
    values=[]
    for start in range(0,len(rows),192):
        batch=rows[start:start+192].astype(np.int64)
        pieces=batch[:,:32]
        present=pieces!=768
        totals=present.sum(1)
        kings=batch[:,34]
        white=kings%256
        black=(kings//256)^56
        phase=np.minimum(24,(np.array([0,1,1,2,4,0]*2+[0])[pieces//64]).sum(1))
        mat=np.array([100,320,330,500,900,0]*2+[0])[pieces//64].sum(1)
        base=(z['mg'][pieces].sum(1)*phase+z['eg'][pieces].sum(1)*(24-phase))//24
        direct=z['w2'].reshape(8,1025).astype(np.int64)
        x=[]
        for side,k in enumerate((white,black)):
            local=pieces.copy()
            if side:
                local=((pieces//64+6)%12)*64+(pieces%64^56)
            ids=local+768*(2*(k//16)+(k%8)//4)[:,None]
            w=z['w1']
            selected=w[np.where(present,ids,0)]
            a=z['b1'].astype(np.int64)+np.where(present[:,:,None],selected,0).sum(1)
            a=np.clip(a,0,255)
            x.append(a[:,:512]*a[:,512:])
        feats=np.concatenate(x,1)
        flip=batch[:,35].astype(bool)
        feats[flip]=np.concatenate((x[1][flip],x[0][flip]),1)
        base[flip]*=-1
        h=np.minimum(7,(totals-2)//4)
        dot=(direct[h,:1024]*feats).sum(1)+direct[h,1024]*65025
        if 'projection' in z:
            # Scalar formula per piece bucket with int64 dot products.
            for j in range(8):
                use=h==j
                a=(feats[use]>>9) @ z['projection'][j].T.astype(np.int64)
                u=np.minimum(255,np.maximum(0,(a+z['offset'][j]+64)//128))
                dot[use]+=(u*u*z['final'][j]).sum(1)
        blended=(base+dot*400//(4096*65025))*(208+mat//120)//256
        v=blended-(blended*batch[:,33])//212
        values.extend(np.clip(v,-20000,20000))
    return np.array(values)

def regret(a,original_delta):
    # Maximise root score. The smaller opponent score identifies the chosen move.
    best=np.maximum(original_delta,0.)
    picks=a[:,0]>a[:,1]
    chosen=original_delta*picks
    tie=a[:,0]==a[:,1]
    chosen[tie]=.5*original_delta[tie]
    return best-chosen

def verify_scores(bundle):
    assert sha(Q/'quality.py')=='5c3c3a7ff84c60565a1c4316e2728c522953b49a11a74184a62ff23ce28efc93'
    sys.path.insert(0,str(Q))
    import quality
    src,grades,count=quality.inputs()
    h=read(R/'checked.json')
    assert sha(T/'scores.npz')==h['inputs']['net4-product-transfer/scores.npz']
    with np.load(T/'scores.npz',allow_pickle=False) as z:
        rows=np.concatenate([src,z['rows'].reshape(-1,36)])
        assert np.array_equal(bundle['decision_ids'],z['id'])
        ids=z['id']
        n,quiet,reply,valid,deep=z['tags'].T
        for name,selection,k in [('primary',quiet*reply==1,0),('eligible',n>=7,0),('quiet_deep',quiet*reply*deep==1,1)]:
            v=bundle[name+'_evidence']
            assert np.array_equal(ids[selection],bundle[name+'_id'])
            assert np.array_equal(v[:,4],-z['prices'][selection,k])
            assert np.array_equal(v[:,5],z['groups'][selection])
            assert np.array_equal(v[:,6],n[selection])
            for j,arm in enumerate(['base','trial']):
                predicted=bundle[arm][len(src):].reshape(-1,2)[selection]
                assert np.array_equal(v[:,j*2:j*2+2],predicted)
    k=837+2*1536
    for name,label,key,lo,hi in [('120k','sf18_lo','sf18_frame',837,k),('500k','sf18_hi','sf18_frame',837,k),
                                  ('archive','archive','holdout_frame',k,len(src))]:
        v=bundle[name+'_evidence']
        for j,arm in enumerate(['base','trial']):
            assert np.array_equal(v[:,j*2:j*2+2],bundle[arm][lo:hi].reshape(-1,2))
        grade=grades[label].reshape(-1,2).astype(np.int64)
        assert np.array_equal(v[:,4],np.clip(grade[:,1]-grade[:,0],-300,300))
        assert np.array_equal(v[:,5],grades[key])
        assert np.array_equal(v[:,6],count[1536:] if name=='archive' else count[:1536])
    assert h['rows']==hashlib.sha256(rows).hexdigest()
    # Every protected and regraded position and game child, plus 4096 archive positions.
    ix=np.r_[np.arange(k),np.random.default_rng(SEED).choice(np.arange(k,len(src)),4096,replace=False),
             np.arange(len(src),len(rows))]
    assert len(np.unique(ix))==len(ix)
    for arm,weights in [('base',P/'epoch-4.npz'),('trial',W/'epoch-4.npz')]:
        with np.load(weights,allow_pickle=False) as archive:z=dict(archive)
        y=independent(z,rows[ix])
        assert np.array_equal(y,bundle[arm][ix])
    return len(ix)

def main():
    assert __debug__
    report=read(R/'graded.json')
    assert sha(W/'verified.json')==report['report'] and sha(W/'epoch-4.npz')==report['weights']
    assert sha(R/'choices.py')==report['meta']['code']
    assert report['meta']['seed']==SEED and sha(R/'decisions.npz')==report['matched']
    assert sha(P/'epoch-4.npz')==report['meta']['inputs']['net4-product1024/fast/run-4/epoch-4.npz']
    with np.load(R/'decisions.npz',allow_pickle=False) as data:bundle=dict(data)
    exact=verify_scores(bundle)
    for name,panels in report['results'].items():
        t=bundle[name+'_evidence']
        price=-t[:,4]
        a=regret(t[:,:2],price)
        b=regret(t[:,2:4],price)
        assert np.array_equal(a,regret(t[:,1::-1],-price)) and np.array_equal(b,regret(t[:,3:1:-1],-price))
        pc=t[:,6]
        for key,span in [('all',pc>0),('7-20',pc<21),('21-28',(pc>=21)&(pc<=28)),('29-32',pc>=29)]:
            if not span.any():continue
            rec=panels[key]
            gain=(a-b)[span]
            assert rec['n']==len(gain) and rec['base']==a[span].mean() and rec['trial']==b[span].mean()
            assert rec['saved']==gain.mean() and rec['better']==(gain>0).sum() and rec['worse']==(gain<0).sum()
            labels=t[span,5].astype(int)
            sizes=np.bincount(labels)
            sums=np.bincount(labels,weights=gain)
            assert int((sizes>0).sum())==rec['groups']
            if key=='all':
                groups=np.flatnonzero(sizes)
                rng=np.random.default_rng(SEED)
                draws=[]
                for _ in range(80):
                    ids=rng.choice(groups,(250,len(groups)))
                    draws.extend(sums[ids].sum(1)/sizes[ids].sum(1))
                assert np.allclose(np.percentile(draws,[2.5,97.5]),rec['interval'],rtol=0,atol=1e-12)
    c,d=[read(R/f'cold-{v}.json') for v in (12,14)]
    assert c['files']==d['files'] and c['results']==d['results'] and len(c['results'])==10
    assert c['files']['weights.npz']==report['weights'] and c['script']==d['script']==sha(R/'package_check.py')
    assert c['trained']==d['trained']==report['meta']['key'] and c['bytes']==d['bytes']
    checks=dict(quality=all(report['criteria'].values()),startup12=c['seconds']<30,bytes=c['bytes']<50000000,
                memory=max(max(z['memory'].values()) for z in [c,d])<2000000000)
    assert checks['quality']==report['quality_pass']
    summary=dict(comparison=sha(R/'graded.json'),audit=sha(R/'audit.py'),checks=checks,
         cold=[sha(R/f'cold-{v}.json') for v in (12,14)],complete_searches=10,
         exact_scores_per_network=int(exact),eligible_for_review=all(checks.values()))
    out=R/'audit.json'
    if not out.exists():
        with out.open('x') as f:json.dump(summary,f,sort_keys=True,indent=1)
    assert read(out)==summary
    print(summary)

if __name__=='__main__':main()

"""Two views of the same teaching signal. Code is shared by the recipe and readout."""
from pathlib import Path
import numpy as np
import recipe as r
S=r.W/'net4-product-pv-source'
Q=r.W/'net4-product-pv-quality'
V=r.W/'net4-product-review12'
SHUFFLE=20122625
BOOT=20122626
def files():
    return [S/'manifest.json',S/'prepared.json',Q/'findings.json',Q/'probe.json',Q/'scores.npz',V/'sources.json',
            r.R/'values.py',r.R/'adapt.py',r.R/'compare.inc',r.R/'parent.json',r.W/'net4-sibling-train/run/comparison.npz']
def check():
    assert r.sha(S/'manifest.json')=='e25ebdaec863efe41f00560c886770d4bb54f1f724b6c22056995d02b9cb1a5e'
    assert r.sha(Q/'findings.json')=='bc6ca300dec88b0bb8b492dc467bc3079542bd2688d00a5474bd31f679f7d29c'
    assert r.sha(V/'sources.json')=='aa8cb143e7720f3c6b6b2fdc8ad191ec1710314dcbafa5a446f44ccf0b283ea3'
    assert r.sha(r.SOURCE/'manifest.json')=='8228ff691c5b74ca4f546bb3aee71741ba75c2f94a38cddc96aaa8b8cad78f7a'
    assert r.sha(r.W/'net4-sibling-train/run/comparison.npz')=='c680a2286a20f9b4949e2d496e80335b43d389ee9bd701d0e41f2ac4dbd602ba'
    assert r.sha(r.W/'net4-scale812/data/manifest.json')=='da9eab5778a918329345942b50718a91c6bd5483861ebd724af333bc7db3bea0'
    m=r.read(S/'manifest.json')
    assert m['complete'] and m['confirmed_train_pairs']==366063 and m['confirmed_holdout_pairs']==22876
    assert m['prepared']==r.sha(S/'prepared.json') and m['prior_positions']==811597824
    src=r.read(Q/'findings.json')
    assert src['eligible'] and len(src['criteria'])==8 and all(src['criteria'].values())
    for key,digest in src['inputs'].items():assert r.sha(r.W/key)==digest
def arr(info):
    path=S/info['path']
    assert path.parent==S and r.sha(path)==info['sha256']
    x=np.load(path,mmap_mode='r',allow_pickle=False)
    assert x.flags.c_contiguous and len(x)==info['rows']
    return x
def validate_pv(x,y,z):
    n=len(x)
    assert x.shape==(n,2,36) and y.shape==(n,13) and z.shape==(n,6)
    assert x.dtype==np.int16 and y.dtype==np.uint64 and z.dtype==np.uint32
    rows=x.reshape(-1,36)
    pcs=rows[:,:32]
    count=(pcs<768).sum(1)
    assert np.all((pcs>=0)&(pcs<=768)) and np.all((count>=21)&(count<=28))
    assert np.all((pcs[:,1:]>pcs[:,:-1])|(pcs[:,1:]==768))
    k=z[:,2]
    assert np.isin(k,[2,4,6]).all()
    assert (x[:,0,35]==x[:,1,35]).all() and np.isin(x[:,:,35],[0,1]).all()
    assert ((x[:,:,33]>=0)&(x[:,:,33]<=k[:,None])).all()
    gap=x[:,0,32]-x[:,1,32]
    assert ((gap>=10)&(gap<=180)).all() and (np.abs(x[:,:,32].astype(np.int64))<=300).all()
    for code,square in ((5,rows[:,34]&255),(11,rows[:,34]>>8)):
        assert ((square>=0)&(square<64)).all() and ((pcs//64==code).sum(1)==1).all()
        assert ((pcs==(code*64+square)[:,None]).sum(1)==1).all()
    j=np.arange(n)
    assert ((y!=0)==(np.arange(13)[None,:]<=2*k[:,None])).all()
    assert np.array_equal(r.board_keys(rows).reshape(-1,2),np.column_stack([y[j,k],y[j,k*2]]))
def data(audit):
    check()
    old,protected=r.quiet_data(audit)
    m=r.read(S/'prepared.json')
    forbid=arr(m['train_blocked'])
    base=arr(m['blocked'])
    assert (forbid[1:]>forbid[:-1]).all() and r.contains(forbid,protected).all() and base[0]>0
    out={}
    for kind in ('holdout','train'):
        a=m[kind]
        x,y,z=[arr(a[label]) for label in ('rows','keys','source')]
        q=old[kind]
        assert (len(q['rows']),len(x))==((100418,22876) if kind=='holdout' else (1535606,366063))
        assert set(q['src'][:,0])==set(z[:,0])
        if audit:
            for i in range(0,len(q['rows']),16384):
                assert r.contains(base,q['keys'][i:i+16384]).all()
            for i in range(0,len(x),16384):
                sl=slice(i,i+16384)
                validate_pv(x[sl],y[sl],z[sl])
                assert not r.contains(base if kind=='holdout' else forbid,y[sl]).any()
                if kind=='holdout':assert r.contains(forbid,y[sl][y[sl]!=0]).all()
        if kind=='holdout':
            out[kind]=dict(rows=np.concatenate((q['rows'],x)),frame=np.concatenate((q['src'][:,0],z[:,0])),
                quiet=len(q['rows']),pv_src=z)
        else:
            perm=np.random.default_rng(SHUFFLE).permutation(len(q['rows'])+len(x))
            mixed=np.concatenate((q['rows'],x))[perm]
            assert r.steps(len(mixed))==465 and len(mixed)==1901669
            assert np.all((mixed[:,0,32]>mixed[:,1,32])==(perm>=len(q['rows'])))
            out[kind]=dict(rows=mixed)
    return out,forbid

def loss_arrays(ref,actor):
    assert ref.shape==actor.shape and ref.ndim==2 and ref.shape[1]==2
    change=lambda z:z[:,0].astype(np.int64)-z[:,1]
    g=change(ref).clip(-300,300)
    return dict(mae=abs(ref.astype(np.int64)-actor).mean(1),
                cost=.5*(1-np.sign(g)*np.sign(change(actor)))*abs(g))
def metrics(target,parent,trial,frame,clip=False):
    n=len(frame)
    y,a,b=[np.asarray(x,dtype=np.int64).reshape(n,2) for x in (target,parent,trial)]
    if clip:y,a,b=[x.clip(-500,500) for x in (y,a,b)]
    groups,ix=np.unique(frame,return_inverse=True)
    assert len(groups)==16
    boot=np.random.default_rng(BOOT).multinomial(16,np.ones(16)/16,size=20000)
    mass=boot@np.bincount(ix)
    p=loss_arrays(y,a);q=loss_arrays(y,b)
    result=dict(n=n)
    for key,x in p.items():
        gain=x-q[key]
        per=np.bincount(ix,weights=gain)
        result[key]=dict(parent=float(x.mean()),trial=float(q[key].mean()),gain=float(gain.mean()),
            interval=np.quantile(boot@per/mass,[.025,.975]).tolist(),positive_frames=int((per>0).sum()))
    return result
def panels(target,parent,trial,frames,cut,clip=False):
    assert 0<cut<len(frames) and len(frames)*2==len(target)==len(parent)==len(trial)
    results={}
    for name,ix in [('combined',slice(None)),('quiet',slice(0,cut)),('continuations',slice(cut,None))]:
        x,y,z=[a.reshape(-1,2)[ix] for a in (target,parent,trial)]
        results[name]=metrics(x,y,z,frames[ix],clip)
    return results
def gates(archive,stock,validation,engine):
    score=archive['combined']['mae'];cost=archive['combined']['cost']
    return dict(absolute=score['gain']>=.01*score['parent'] and score['interval'][0]>0,
        both=all(archive[k]['mae']['gain']>0 for k in ('quiet','continuations')),
        preference=cost['gain']>=.10 and cost['interval'][0]>0,
        retained=all(archive[k]['cost']['gain']>=-.10 for k in ('quiet','continuations')),
        stock=stock['combined']['mae']['gain']>0 and stock['combined']['cost']['gain']>=-.50,
        replay_validation=validation['trial']<=1.01*validation['parent'],
        external_mae=engine['trial']['mae']<=engine['parent']['mae']+1.)


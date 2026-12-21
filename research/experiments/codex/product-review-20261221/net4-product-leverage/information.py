"""Apply archived integer equations to archived records. One desktop thread."""
import sys, os, time
from games import R,D,sha,read,emit
from opportunities import inputs
import numpy as np
import chess
prior=D/'net4-product-review12'
assert sha(prior/'cross.json')=='38ab789617a618ea31fe445ea5242ea8b325e90f500de12ec82040d8cbf8afc0'
assert sha(prior/'quality.py')=='0af58bc621d5a6a55bc6cf37facdd5517784325290c82ba74e5bf3d8b5831988'
sys.path.insert(0,str(prior))
import quality as q

def load():
    names=read(prior/'cross.json')['files']
    def checked(rel):
        p=D/rel
        assert sha(p)==names[rel]
        return p
    wire=D/'net4-product-transfer/scores.npz'
    assert sha(wire)=='af315838991aa92cedffd060d022f41b9fca6133ee705b5c65e88eac434a2855'
    z=dict(np.load(wire,allow_pickle=False))
    protected=read(checked('net4-width512/test.json'))
    checks=np.array([q.encode(x['fen']) for x in protected],np.int16)
    assert checks.shape==(837,36)
    rows,_=inputs()
    gid={k:i for i,k in enumerate(sorted({x['opening'] for x in rows}))}
    roots=[];meta=[]
    for i,x in enumerate(rows):
        u=x['decision']
        if u['pc']<7 or u['in_check']:continue
        b=chess.Board(u['fen'])
        assert not b.is_check() and b.is_valid()
        m=b.parse_uci(x['alt'])
        if b.is_capture(m) or m.promotion or b.gives_check(m):continue
        roots.append(q.encode(u['fen']))
        meta.append([i,u['pc'],x['nom_cp'],gid[x['opening']],int(x['agreement'])])
    meta=np.asarray(meta,np.int32)
    chunks=[checks,np.asarray(roots,np.int16),z['rows'].reshape(-1,36),z['reply'].reshape(-1,36)]
    sizes=np.cumsum([len(c) for c in chunks])
    boards=np.ascontiguousarray(np.concatenate(chunks).astype(np.int16))
    assert np.all((boards[:,:32]!=768).sum(1)>=7)
    arms=[('P','net4-product1024','product1024',1),('512','net4-width512','h512_812m',0),
          ('2048','net4-product2048','product2048',1),('Cross','net4-product1024-cross','cross1024',2)]
    pred={};ids={}
    for tag,loc,label,mode in arms:
        base=loc+'/fast/run-4/'
        rep=checked(base+'verified.json')
        weights=checked(base+'epoch-4.npz')
        ids[tag]=sha(weights)
        y=q.assess(tag,rep,label,mode,weights,boards)
        pred[tag]=y[837:]
        print(tag,len(y),flush=True)
    assert np.array_equal(np.split(pred['P'],sizes[1:-1]-837)[1],z['first_parent'].ravel())
    assert np.array_equal(np.split(pred['P'],sizes[1:-1]-837)[2],z['after_parent'].ravel())
    a=np.stack([pred[k] for k in pred],axis=1)
    p=np.concatenate([a.astype(float),(a[:,1:]+a[:,[0]])*.5],axis=1)
    t,f,b=np.split(p,sizes[1:-1]-837)
    return z,meta,t,f.reshape(-1,2,7),b.reshape(-1,2,7),ids
LABELS=['P','512','2048','Cross','P+512','P+2048','P+Cross']
def stats(errors,idx,mask):
    x=errors[mask].astype(float)
    groups,h=np.unique(idx[mask],return_inverse=True)
    n=len(groups)
    benefit=x[:,[0]]-x
    amount=np.bincount(h,minlength=n)
    totals=np.stack([np.bincount(h,weights=t,minlength=n) for t in benefit.T],axis=1)
    rng=np.random.default_rng(21122603)
    res=[]
    for i in range(20):
        w=rng.multinomial(n,np.full(n,1/n),size=1000).astype(float)
        res.append((w@totals)/(w@amount)[:,None])
    ci=np.quantile(np.vstack(res),[.025,.975],axis=0)
    return dict(n=len(x),groups=n,models={
        k:dict(cost=float(x[:,j].mean()),gain=float(benefit[:,j].mean()),ci=ci[:,j].tolist(),
               better=int((benefit[:,j]>0).sum()),worse=int((benefit[:,j]<0).sum())) for j,k in enumerate(LABELS)})
def results(z,meta,t,f,b):
    ix,pc,teacher,ids,agree=meta.T
    err=abs(np.clip(t,-300,300)-np.clip(teacher[:,None],-300,300))
    root={}
    for key,mask in [('all',pc>=7),('21+',pc>=21),('21-28',(pc>=21)&(pc<=28)),('29+',pc>=29),('7-20',pc<21),
                     ('21+agree',(pc>=21)&(agree==1)),('21+disagree',(pc>=21)&(agree==0))]:
        root[key]=stats(err,ids,mask)
    count,first,reply,scored,deep=z['tags'].T
    quiet=(first==1)&(reply==1)
    def report(y,sign,mask,deep=False):
        diff=(y[:,1,:]-y[:,0,:])*sign
        target=z['prices'][:,[int(deep)]].astype(float)
        c=abs(target)*(.5-.5*np.sign(target*diff))
        return stats(c,z['groups'],mask)
    extra={}
    for label,m in [('eligible',count>=7),('quiet',quiet),('quiet21+',quiet&(count>=21)),
                    ('quiet21-28',quiet&(count>=21)&(count<=28)),('quiet7-20',quiet&(count<=20)),
                    ('firstMatch',quiet&(scored==1)),('firstMatch21+',quiet&(scored==1)&(count>=21)),
                    ('quietDeep',quiet&(deep==1)),('quietDeep21+',quiet&(deep==1)&(count>=21))]:
        extra[label]=report(f,-1,m,'Deep' in label)
    extra['reply']=report(b,1,quiet&(scored==1))
    extra['reply21+']=report(b,1,quiet&(scored==1)&(count>=21))
    assert extra['quiet']['n']==4794 and extra['reply']['n']==4334 and extra['eligible']['n']==6763
    # First check exposed a sign error in the older transfer.py. Independently
    # anchor to the original game mover: after one ply smaller is better.
    truth=z['prices'][quiet,0].astype(float)
    picked=z['first_parent'][quiet].astype(float)
    cheaper_alt=picked[:,1]<picked[:,0]
    regret=np.where(cheaper_alt,np.maximum(-truth,0),np.maximum(truth,0))
    regret[picked[:,1]==picked[:,0]]=abs(truth[picked[:,1]==picked[:,0]])*.5
    assert extra['quiet']['models']['P']['cost']==regret.mean()
    assert abs(extra['quiet']['models']['P']['cost']+4.8669169795577805-abs(truth).mean())<1.e-12
    return root,extra
def main():
    assert __debug__
    z,meta,t,f,b,hashes=load()
    root,extra=results(z,meta,t,f,b)
    out=R/'frozen.npz'
    save=dict(meta=meta,parents=t[:,:4].astype(np.int32),first=f[:,:,:4].astype(np.int32),reply=b[:,:,:4].astype(np.int32))
    if out.exists():
        with np.load(out) as data:
            assert all(np.array_equal(u,data[k]) for k,u in save.items())
    else:
        with out.open('xb') as fd:np.savez_compressed(fd,**save)
    emit('information.json',dict(arms=LABELS,networks=hashes,arrays=sha(out),roots=root,choices=extra))
    for k,v in list(root.items())+list(extra.items()):
        print(k,v['n'],*[round(v['models'][m]['cost'],3) for m in LABELS])
if __name__=='__main__':main()

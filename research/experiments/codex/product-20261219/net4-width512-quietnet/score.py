import os
os.environ['OPENBLAS_NUM_THREADS']='1'
from pathlib import Path
import numpy as np,json,hashlib
def sha(f):
    return hashlib.sha256(Path(f).read_bytes()).hexdigest()
R=Path('../net4-width512-policy')
def dense(p):
    a=np.zeros((len(p),769),dtype='f')
    a[np.arange(len(a))[:,None],p]=1
    return a[:,:768]
def inference(p,params):
    w,b,h,b2=params
    y=dense(p)@w+b
    return y.clip(0,1)@h.T+b2
def ranks(scores,mask):
    x=np.where(mask,scores,-1e6)
    r=(x>x[:,:1]).sum(1)+1
    return r,((x==x[:,:1]).sum(1)-1),np.logaddexp.reduce(x,axis=1)-x[:,0]
def validate(a,params):
    m=a[:,32:].astype(np.int32)
    ids=m//64
    dest=384+(ids//64)*64+(m%64)
    y=inference(a[:,:32],params)
    logits=np.take_along_axis(y,ids,1)+np.take_along_axis(y,dest,1)
    rank,tie,nll=ranks(logits,m>0)
    return np.stack((rank==1,rank<=3,nll,tie,rank),1)
def transform(cases):
    n=len(cases)
    p=cases[:,16:48]-1
    turn=cases[:,7:8]
    flip=turn*56
    p=np.where(p<0,768,(((p//64)+turn*6)%12)*64+((p%64)^flip))
    board=np.full((n,65),-1)
    board=board.astype('i4')
    board[np.arange(n)[:,None],np.where(p<768,p%64,64)]=p//64
    m=cases[:,48::2]
    ok=m>0
    fr=m&127
    to=(m>>7)&127
    sq=np.full(120,-1)
    sq[21+np.arange(64)%8+10*(np.arange(64)//8)]=np.arange(64)
    fr=np.where(ok,sq[fr]^flip,0)
    to=np.where(ok,sq[to]^flip,0)
    piece=np.take_along_axis(board,fr,axis=1)
    assert np.all((piece[ok]>=0)&(piece[ok]<6)) and np.all((fr[ok]!=to[ok]))
    piece=np.where(ok,piece,0)
    ids=piece*64+fr
    dest=384+piece*64+to
    target=(m==cases[:,4:5])
    assert (target.sum(1)==1).all()
    assert (ok.sum(1)==cases[:,6]).all()
    return p,ok,ids,dest,target
def transfer(params):
    files=sorted(R.glob('raw??.npz'))
    assert len(files)==48
    pins=json.loads((R/'hashes.json').read_bytes())
    for f in files: assert sha(f)==pins[f.name]
    z=[np.load(f)['cases'] for f in files]
    roots=np.repeat(np.arange(48),[len(c) for c in z])
    c=np.vstack(z)
    p,ok,fr,to,hit=transform(c)
    pi=inference(p,params)
    logits=np.take_along_axis(pi,fr,1)+np.take_along_axis(pi,to,1)
    raw=c[:,49::2]
    late=c[:,3]>c[:,1]
    old=np.where(ok,raw,-1e9)
    blend=np.where(raw>=88000000,raw,raw+np.clip(logits-np.where(ok,logits,-1e6).max(1,keepdims=True),-4,0)*900.)
    base=(c[:,0]>=2)&((p<768).sum(1)>=14)
    out={}
    stats={}
    for key,score in [('old',old),('policy',logits),('blend',blend)]:
        u=np.where(ok,score,-1e9)
        v=u[hit][:,None]
        greater=(u>v).sum(1)
        equal=(u==v).sum(1)
        best=np.clip(1-greater,0,1)/equal
        top3=np.minimum(1,np.maximum(0,3-greater)/equal)
        rank=greater+(equal+1)*.5
        stats[key]=np.stack((best,top3,rank),1)
        report={}
        for k,t in [('all',base),('late',base&late),('first',base&~late),('late4',base&late&(c[:,0]>=4)),('first4',base&~late&(c[:,0]>=4)),('latehist',base&late&(c[:,5]<88000000)),('latefirst24',base&late&(roots<24)),('latelast24',base&late&(roots>=24))]:
            a=stats[key][t]
            report[k]=[len(a),*a.mean(0).round(5).tolist()]
        out[key]=report
    np.savez_compressed('predict.npz',roots=roots,raw=raw.astype('i4'),ok=ok,logits=logits,hit=hit,base=base,late=late,**stats)
    return out
if __name__=='__main__':
    info=json.loads(Path('result.json').read_bytes())
    assert sha('epoch4.npz')==info['sha']
    z=np.load('epoch4.npz')
    params=[z[k] for k in ('w','b','head','bias')]
    scales=[2048,2048,1024,2097152]
    names=['w','b','head','bias']
    deploy={}
    for k,scale,m in zip(names,scales,params):
        x=(m*scale).round()
        dt='i4' if k=='bias' else 'i2'
        assert np.max(np.abs(x))<np.iinfo(dt).max
        deploy[k]=x.astype(dt)
    assert (int(np.max(abs(deploy['head'])))*64*2048.+np.max(abs(deploy['bias'])))*2<2**31
    np.savez('policy.npz',**deploy)
    quant=[v.astype('f')/s for v,s in zip(deploy.values(),scales)]
    out={}
    for key,pr in [('fp',params),('deployed',quant)]:
        mat=[]
        for j in range(3):
            a=np.fromfile(f'{j}-00.bin',dtype='<i2').reshape(-1,96)
            mat.extend([validate(sub,pr) for sub in np.split(a,8)])
        u=np.vstack(mat).mean(0)
        print(key,u,flush=True)
        out[key]=u.tolist()
    assert abs(out['fp'][2]-info['results'][-1]['all']['nll'])<.0002
    out['cutoff']=transfer(quant)
    out['policy']=sha('policy.npz')
    Path('metrics.json').write_text(json.dumps(out,indent=1))
    for k,d in out['cutoff'].items():print(k,d)

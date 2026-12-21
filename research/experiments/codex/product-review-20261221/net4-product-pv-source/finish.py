"""Verify source, split, exclude and commit arrays. Never modifies earlier corpora."""
import sys,os,hashlib,time,gc
from pathlib import Path
from build import A,F,Q,R,D,X,p,q,np,chess,a,pins,sha,read,pause,write,single,audit,memory,pin,SEED
LOCK='cc8b8ac3da4f917d4b67d34fd55572c91e7392c658685e4a7d7c8f5ed54aed6b'
def flat(keys):return keys.reshape(-1)[keys.reshape(-1)>0]
def put(file,x):
    if file.exists():
        y=np.load(file,mmap_mode='r',allow_pickle=False)
        assert y.dtype==x.dtype and y.shape==x.shape and np.array_equal(x,y),file.name
        return dict(path=file.name,rows=len(y),sha256=sha(file))
    return p.save_array(file,x)
def read_source():
    assert sha(R/'lock.json')==LOCK and pins()==read(R/'lock.json')
    src=read(R/'extraction.json')
    assert src['lock']==LOCK and len(src['frames'])==256
    for i,(v,u) in enumerate(zip(src['frames'],read(A/'sources.json'),strict=True)):
        assert v==read(F/f'{i:03}.json') and v['lock']==LOCK and v['frame']==i
        assert v['split']==u['archive']['task']['split'] and v['records']==u['counts']['complete']
    return src['frames']
def raw(split,frames):
    files=[f for f in frames if f['split']==split]
    count=sum(f['candidates'] for f in files)
    rows=np.empty((count,2,36),'<i2')
    keys=np.empty((count,13),'<u8')
    meta=np.empty((count,6),'<u4')
    start=0
    for f in files:
        pause()
        i=f['frame']
        end=start+f['candidates']
        path=F/f'{i:03}.npz'
        assert sha(path)==f['sha']
        with np.load(path,allow_pickle=False) as z:
            x=z['rows'];y=z['keys'];s=z['source']
            audit(x,y,s)
            assert len(x)==f['candidates'] and int(s[:,3].sum())==f['tactical']
            assert np.all(s[:,0]==i) and 0<s[0,1]<=s[-1,1]<=f['records'] and np.all(s[1:,1]>s[:-1,1])
            rows[start:end],keys[start:end],meta[start:end]=x,y,s
        start=end
    assert start==count
    return rows,keys,meta
def exclusions():
    arr=[np.load(Q/'blocked.npy',allow_pickle=False)]
    assert arr[0].shape==(5186376,) and np.all(arr[0][1:]>arr[0][:-1])
    extra=np.array([k for r in read(Q/'probe.json') for k in r['keys']],dtype='<u8')
    assert len(np.unique(extra))==len(extra)==13824
    arr.append(extra)
    prior=[]
    for i,f in enumerate(read(A/'sources.json')):
        if f['archive']['task']['split']!='holdout':continue
        fp=A/f'frames/{i:03}.npz'
        assert sha(fp)==f['sha256']
        with np.load(fp,allow_pickle=False) as z:prior.append(z['keys'].reshape(-1))
    assert len(prior)==16
    arr.append(np.concatenate(prior))
    assert len(arr[2])==3*113257
    game=read(X)
    assert len(game)==20648
    survey=[]
    for r in game:
        d=r['decision']
        b=chess.Board(d['fen'])
        assert b.is_valid() and d['eligible']
        survey.append(a.idkey(b))
        for m in (d['move'],r['alt']):
            b.push_uci(m)
            survey.append(a.idkey(b));b.pop()
    arr.append(np.array(survey,dtype='<u8'))
    return np.unique(np.concatenate(arr))
def overlap(keys,blocked):
    deny=np.zeros(len(keys),bool)
    for i in range(0,len(keys),8192):
        x=keys[i:i+8192]
        deny[i:i+len(x)]=q.contains(blocked,x).any(1)
    return deny
def accept(keys,blocked):
    assert blocked[0]>0 and np.all(blocked[1:]>blocked[:-1])
    veto=overlap(keys,blocked)
    ids=np.flatnonzero(~veto)
    elig=keys[ids].ravel()
    hit=np.unique(elig,return_index=True)[1]
    first=elig==0
    first[hit]=True
    accepted=ids[first.reshape(-1,13).all(1)]
    return accepted,dict(candidates=len(keys),excluded=int(veto.sum()),repeated=len(ids)-len(accepted),retained=len(accepted))
def assemble(split,arrays,blocked,seed):
    rows,keys,meta=arrays
    ids,stats=accept(keys,blocked)
    assert len(ids)>0
    order=np.random.default_rng(seed).permutation(ids)
    info=dict(counts=stats,seed=seed)
    y=meta[order]
    assert len(np.unique(y[:,0]))==(16 if split=='holdout' else 240)
    info['tactical']=int(y[:,3].sum())
    info['distance']={str(k):int((y[:,2]==k).sum()) for k in (2,4,6)}
    info['white']=int((rows[order,0,35]==0).sum())
    info['identities']=int((1+2*y[:,2]).sum())
    for name,data in [('source',meta),('keys',keys),('rows',rows)]:info[name]=put(R/f'{split}.{name}.npy',data[order])
    return info
def main():
    pin(11);pause()
    memory(2.5)
    with single():
        assert not (R/'prepared.json').exists()
        frames=read_source()
        pre=exclusions()
        blocked=put(R/'blocked.npy',pre)
        held=raw('holdout',frames)
        heldkeys=np.unique(flat(held[1]))
        assert heldkeys[0]>0
        pause()
        old,prior=q.previous(heldkeys,R/'prior',q.key_index(),pause)
        combined=np.union1d(pre,old)
        h=assemble('holdout',held,combined,SEED+2)
        print('holdout',h['counts'],prior['unique_holdout_hits'],flush=True)
        del held,combined
        protect=np.union1d(pre,heldkeys)
        all_excluded=put(R/'train-blocked.npy',protect)
        del pre
        gc.collect();pause();memory(1.9)
        train=raw('train',frames)
        t=assemble('train',train,protect,SEED+1)
        print('train',t['counts'],flush=True)
        write(R/'prepared.json',dict(lock=LOCK,finish=sha(R/'finish.py'),extraction=sha(R/'extraction.json'),
             blocked=blocked,train_blocked=all_excluded,raw_held_identities=len(heldkeys),prior=prior,
             train=t,holdout=h))
        print(sha(R/'prepared.json'))
if __name__=='__main__':main()

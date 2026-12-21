"""Independent source re-decode and partition checks. Publish the manifest last."""
from pathlib import Path
import sys,hashlib,json,collections,random,subprocess,os,ctypes,gc
import build as b
sys.path.insert(0,str(b.R))
import finish as h
assert Path(h.__file__).resolve()==b.R/'finish.py'
from build import A,F,Q,R,D,X,p,q,np,chess,a,pins,sha,read,pause,write,single,memory,pin,SEED
def loaded(rec):
    f=R/rec['path']
    assert f.parent==R and sha(f)==rec['sha256']
    arr=np.load(f,mmap_mode='r',allow_pickle=False)
    assert len(arr)==rec['rows'] and arr.flags.c_contiguous
    return arr
def one(raw,x,keys,info):
    i,line,k,tac,depth,n=map(int,info)
    obj=json.loads(raw)
    e=sorted((m for m in obj['evals'] if len(m['pvs'])>1),key=lambda m:(-m['depth'],-m['knodes'],-len(m['pvs'])))[0]
    assert e['depth']==depth>=18 and e['knodes']==n>=100 and k in (2,4,6)
    root=chess.Board(obj['fen']+' 0 1')
    assert root.is_valid()
    ids=[p.fen_key(root.fen())]
    events=[root.is_check()]
    paths=e['pvs'][:2]
    assert paths[0]['line'].split()[0]!=paths[1]['line'].split()[0]
    cp=[int(t['cp']) if root.turn else -int(t['cp']) for t in paths]
    assert 10<=cp[0]-cp[1]<=180 and max(map(abs,cp))<=300
    for j,t in enumerate(paths):
        seq=t['line'].split()
        y=root.copy()
        assert len(seq)>k
        for m in seq[:k]:
            mv=chess.Move.from_uci(m)
            assert mv in y.legal_moves
            events.append(y.is_capture(mv) or mv.promotion is not None)
            y.push(mv)
            assert y.is_valid()
            events.append(y.is_check())
            ids.append(p.fen_key(y.fen()))
        mv=chess.Move.from_uci(seq[k])
        assert y.turn==root.turn and not y.is_check()
        assert mv in y.legal_moves and not y.is_capture(mv) and not mv.promotion
        pcs=sorted(64*(pc.piece_type-1+6*int(not pc.color))+sq for sq,pc in y.piece_map().items())
        assert 21<=len(pcs)<=28
        expected=pcs+[768]*(32-len(pcs))+[cp[j],y.halfmove_clock,y.king(True)+256*y.king(False),int(not y.turn)]
        assert x[j].tolist()==expected
    assert len(set(ids))==1+2*k and keys.tolist()==ids+[0]*(12-2*k) and int(any(events))==tac
def independent_samples(frames):
    details=[]
    for i,(v,s) in enumerate(zip(frames,read(A/'sources.json'),strict=True)):
        pause()
        raw=b.lines(i,s)
        with np.load(F/f'{i:03}.npz',allow_pickle=False) as f:
            x=f['rows'];y=f['keys'];z=f['source']
        assert len(z)==v['candidates'] and z.shape[1]==6 and int(z[:,3].sum())==v['tactical']
        perm=list(range(1,len(raw)-1))
        random.Random(20122622+i).shuffle(perm)
        expected=np.empty(len(raw),np.uint8)
        for j,k in enumerate((2,4,6)):expected[perm[j::3]]=k
        assert np.array_equal(expected[z[:,1]],z[:,2])
        picks=[]
        for j,k in enumerate((2,4,6)):
            ids=np.flatnonzero(z[:,2]==k)
            assert len(ids)>=3
            picks.extend(ids[np.linspace(0,len(ids)-1,3 if j!=1 else 2,dtype=int)].tolist())
        assert len(set(picks))==8
        for t in picks:one(raw[z[t,1]],x[t],y[t],z[t])
        details.append(dict(frame=i,lines=z[picks,1].tolist()))
        del raw,perm
    return details
def checkprior(info,keys):
    assert sha(q.SCALE/'manifest.json')==q.MANIFEST
    parts=q.key_index()
    d=p.digest(keys.tobytes())
    assert len(parts)==288 and d==info['probe_sha256'] and info['rows']==811597824
    assert len(info['batches'])==24
    hits=[]
    for index in range(0,288,12):
        f=R/f'prior/{index:03}.json'
        assert sha(f)==info['batches'][f.name]
        x=read(f)
        assert x['probes']==d and x['parts']==parts[index:index+12]
        assert x['digest']==p.digest(np.array(x['keys'],'<u8').tobytes())
        hits.extend(x['keys'])
    old=np.unique(np.asarray(hits,'<u8'))
    assert len(old)==info['unique_holdout_hits'] and np.isin(old,keys,kind='sort').all()
    return old
def checkset(meta,split,frames,rows,deny):
    x,y,z=rows
    arrays=[loaded(meta[k]) for k in ('rows','keys','source')]
    count=meta['counts']
    assert count['candidates']==len(x) and all(len(a)==count['retained'] for a in arrays)
    mask=np.zeros(len(x),bool)
    for i in range(0,len(x),32768):
        pause()
        batch=y[i:i+32768]
        pos=np.searchsorted(deny,batch)
        mask[i:i+len(batch)]=(batch==deny[np.minimum(pos,len(deny)-1)]).any(1)
    assert mask.sum()==count['excluded']
    ids=np.flatnonzero(~mask)
    vals=y[ids]
    # Stable sorted repeated-key veto, independent from unique(return_index=True).
    t=vals.ravel()
    at=np.argsort(t,kind='stable')
    t=t[at]
    bad=(t[1:]>0)&(t[1:]==t[:-1])
    veto=np.zeros(len(ids),bool)
    veto[at[1:][bad]//13]=True
    assert int(veto.sum())==count['repeated']
    keep=ids[~veto].copy()
    del vals,t,at,bad,veto
    assert meta['seed']==(20122624 if split=='holdout' else 20122623)
    np.random.default_rng(meta['seed']).shuffle(keep)
    assert len(keep)==count['retained']
    for i in range(0,len(keep),8192):
        pause()
        zslice=slice(i,i+8192)
        for old,new in zip(rows,arrays,strict=True):
            assert old.dtype==new.dtype and np.array_equal(old[keep[zslice]],new[zslice])
        b.audit(*(r[zslice] for r in arrays))
    assert len(np.unique(arrays[2][:,0]))==(16 if split=='holdout' else 240)
    assert int(arrays[2][:,3].sum())==meta['tactical']
    assert int((arrays[0][:,0,35]==0).sum())==meta['white']
    assert sum(meta['distance'].values())==len(keep)
    allkeys=h.flat(arrays[1])
    assert len(allkeys)==meta['identities']==len(np.unique(allkeys))
    return len(keep)
def main():
    pin(11);memory(2.25);pause()
    with single():
        frames=h.read_source()
        prep=read(R/'prepared.json')
        assert prep['finish']==sha(R/'finish.py') and prep['extraction']==sha(R/'extraction.json') and prep['lock']==h.LOCK
        pre=loaded(prep['blocked'])
        assert np.array_equal(pre,h.exclusions()) and int(pre[0])>0
        raw=h.raw('holdout',frames)
        ids=np.unique(h.flat(raw[1]))
        assert len(ids)==prep['raw_held_identities']
        old=checkprior(prep['prior'],ids)
        n=checkset(prep['holdout'],'holdout',frames,raw,np.union1d(pre,old))
        del raw
        veto=loaded(prep['train_blocked'])
        assert np.array_equal(veto,np.union1d(pre,ids))
        k=checkset(prep['train'],'train',frames,h.raw('train',frames),veto)
        gc.collect()
        details=independent_samples(frames)
        assert len(details)==256 and sum(len(s['lines']) for s in details)==2048
        write(R/'checked.json',details)
        out=dict(v=1,complete=True,prepared=sha(R/'prepared.json'),frame_redecodes=sha(R/'checked.json'),
            confirmed_holdout_pairs=n,confirmed_train_pairs=k,prior_positions=811597824,verify=sha(R/'verify_local.py'),
            exclusions=sha(R/'train-blocked.npy'),keys='64-bit board and side, pad 0 at end',
            cp='positive for endpoint side to move. first - second is strictly positive',inputs=read(R/'lock.json'))
        write(R/'manifest.json',out)
        print('verified',k,n,sha(R/'manifest.json'))
if __name__=='__main__':main()

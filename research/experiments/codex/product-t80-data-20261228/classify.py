"""One full exclusion pass split by top two key bits to bound memory."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from fetch import (AUDIT, PREV, HERE, PRIVATE, TAKE, SEED, N, put, read, sha, checked,
                   prior, background, ranges)

for name,h in [
    ('prepare.py','edd5329b934ccefcaeafc89053ba97802a842d65f50c24c292a208507ba5f216'),
    ('config.py','07ac2a62438c94218ecd60dcccf06edb0f4b7b2ec1788a92cb24fa21dc8c90d3'),
    ('sources.py','e2cbcb4ca00a1491360b2acb2fe6c639696f569e45476b1ef8caeaad6da9c52f')]:
    checked(PREV/name,h)
sys.path.insert(0,str(PREV))
import prepare as old
import chess
import numpy as np
assert Path(old.__file__).resolve()==PREV/'prepare.py'
KEYS=checked(AUDIT/'legacy_keys.json','05b3170210470245ae063fe7c83bad0d58663100cc8150da724cf8176a5a47d5')
DT=prior.binary_format()
SIZE=1<<27

def raw(r):
    arr=np.fromfile(PRIVATE/r['spec']['id']/'accepted.bin',dtype=DT)
    assert prior.hashlib.sha256(arr).hexdigest()==r['accepted.bin']
    assert len(arr)==r['counts'][1] and arr.dtype.itemsize==80
    return arr

def blocked_keys():
    path=checked(PREV/'private/blocked.npy','5d762580424d3153548feb35b67e8e4390bded94291dc45d92230bb09c086485')
    banned=old.protected() | set(read(AUDIT/'private/quarantine.json'))
    banned.discard(0)
    a=np.load(path,allow_pickle=False)
    assert len(banned)==825023 and np.array_equal(a,np.array(sorted(banned),'<u8'))
    tests=read(checked(prior.MODEL/'test.json','bc4ee21d3f80346a2cfe179212eb1bd0413b5d24d40b89c063f1bbaa0984e2f9'))
    assert len(tests)==837
    for rec in tests:
        b=chess.Board(rec['fen'])
        h=old.mix(1234567+int(not b.turn))
        for sq,p in b.piece_map().items():
            h^=old.mix(0x987654321+(p.piece_type-1+6*int(not p.color))*64+sq)
        banned.add(old.mix(h))
    a=np.array(sorted(banned),'<u8')
    assert a.min()>0
    return a

def checked_keys(p,h):
    keys=np.fromfile(p,'<u8')
    assert prior.hashlib.sha256(keys).hexdigest()==h and keys.min()>0
    return keys

def keyfile(i):
    return PRIVATE/f't80-{i:02}'/'new.keys'

def masks(i):
    return PRIVATE/f't80-{i:02}'/'status.bin'

def subset(keys,part):
    return (keys>>62)==part

def partition(ids,blocked,legacy,part):
    table=np.zeros(SIZE,'<u8')
    flags=np.zeros(SIZE,'u1')
    count=0
    for ix,h in enumerate(ids):
        k=checked_keys(keyfile(ix),h)
        ones=k[subset(k,part)]
        count+=len(ones)
        assert count+len(blocked)<.65*SIZE
        old.add(table,flags,ones,0)
    old.add(table,flags,blocked[subset(blocked,part)],1)
    for r in legacy:
        k=checked_keys(prior.OLD/'data'/r['file'],r['keys'])
        assert len(k)==r['count']==TAKE
        old.mark_old(table,flags,k[subset(k,part)])
    for ix,h in enumerate(ids):
        k=checked_keys(keyfile(ix),h)
        v=np.fromfile(masks(ix),'u1') if part else np.full(len(k),255,'u1')
        mask=subset(k,part)
        assert np.all(v[mask]==255)
        v[mask]=old.exclude(table,flags,k[mask])
        v.tofile(masks(ix))
    print('Matched partition',part,count,flush=True)
    return count

def select(recs):
    old.checks()
    blocked=blocked_keys()
    legacy=read(KEYS)
    assert len(legacy)==288 and sum(r['count'] for r in legacy)==811597824
    ids=[]
    for ix,r in enumerate(recs):
        assert r['spec']['id']==f't80-{ix:02}' and not r['counts'][-1]
        a=raw(r)
        assert old.check(a)
        k=a['key'].copy()
        k.tofile(keyfile(ix))
        ids.append(prior.hashlib.sha256(k).hexdigest())
        del a,k
    print('Recomputed keys in',len(recs),'frames',len(blocked),'blocked keys',flush=True)
    splits=[partition(ids,blocked,legacy,i) for i in range(4)]
    assert sum(splits)==sum(r['counts'][1] for r in recs)
    notes=[]
    for ix,r in enumerate(recs):
        v=np.fromfile(masks(ix),'u1')
        assert len(v)==r['counts'][1] and v.max()<=7
        eligible=int(np.count_nonzero(v==0))
        notes.append(dict(id=r['spec']['id'],count=len(v),eligible=eligible,
            protected=int(np.count_nonzero(v&1)),old=int(np.count_nonzero(v&2)),
            duplicate=int(np.count_nonzero(v&4)),selected=min(eligible,TAKE),
            key_sha=ids[ix],status=sha(masks(ix))))
    for ix,n in enumerate(notes):
        need=max(0,TAKE-n['eligible'])
        for other in notes[ix+1:]+notes[:ix]:
            extra=min(need,other['eligible']-other['selected'])
            other['selected']+=extra
            need-=extra
            if not need:break
        assert need==0,'Insufficient source positions'
    assert sum(n['selected'] for n in notes)==N*TAKE
    for ix,n in enumerate(notes):
        v=np.fromfile(checked(masks(ix),n['status']),'u1')
        idx=np.flatnonzero(v==0).astype('<u4')
        np.random.Generator(np.random.PCG64(SEED+ix)).shuffle(idx)
        path=PRIVATE/n['id']/'indices.npy'
        np.save(path,idx[:n['selected']],allow_pickle=False)
        n['indices']=sha(path)
    record=dict(source=sha(HERE/'acquired.json'),ranges=sha(HERE/'ranges.json'),decoder=prior.PROBE,
        code=sha(HERE/'classify.py'),fetch=sha(HERE/'fetch.py'),old=sha(KEYS),seed=SEED,
        partitions=splits,blocked_count=len(blocked),blocked=prior.hashlib.sha256(blocked).hexdigest(),
        numpy=np.__version__,records=notes)
    put(HERE/'selection.json',record)
    print({k:sum(n[k] for n in notes) for k in ('count','eligible','protected','old','duplicate','selected')})

if __name__=='__main__':
    background()
    if sys.argv[1:]==['check']:
        old.checks()
        print('Protected keys',len(blocked_keys()))
    else:
        assert not sys.argv[1:]
        recs=read(HERE/'acquired.json')
        assert [r['spec'] for r in recs]==ranges()
        select(recs)

"""Build a nested dataset and audit every retained row. Restartable at shard boundaries."""
from pathlib import Path
import os,sys,json,shutil,subprocess,time,hashlib
import numpy as np
from build import unique,sha,dt
from audit import key,check
from fast import cache
import zstandard as z
R=Path(__file__).resolve().parent
O=R.parent/'net4-data-rebuild'
D=R/'data'; F=R/'fast'; B=F/'blocks'
for p in (D,B): p.mkdir(exist_ok=True)
def load(p):return json.loads(p.read_bytes())
def put(p,d):
    q=p.with_suffix('.tmp')
    q.write_text(json.dumps(d,indent=2))
    q.replace(p)
def pause():
    if (R/'pause.request').exists():
        print('Paused before next shard',flush=True)
        sys.exit(75)
def main():
    assert dt.itemsize==80 and sha('thin.exe')=='6b6c6878c1bdbb161273da470718436d8e574170abbb622ed80c341f617d0761'
    assert sha(O/'data/manifest.json')=='225c0d6d02118490f55e42a33d022b828128f8b0686936e1a732df00a3d5d13d'
    assert sha('test.json')=='bc4ee21d3f80346a2cfe179212eb1bd0413b5d24d40b89c063f1bbaa0984e2f9'
    orig=load(O/'data/manifest.json')
    old={r['file']:r for r in orig['train']}
    val=orig['validation']
    vp=D/val['file']
    if not vp.exists():shutil.copyfile(O/'data'/val['file'],vp)
    assert sha(vp)==val['sha256']
    v=np.fromfile(vp,dt)
    assert len(v)==262144 and not len(check(v,np.zeros(2,np.uint64)))
    test=load(R/'test.json')
    assert len(test)==837
    blocked=np.zeros(2**20,np.uint64)
    for k in set(map(int,v['key']))|{key(r['fen']) for r in test}:
        assert k
        j=k&(len(blocked)-1)
        while blocked[j]:j=(j+1)&(len(blocked)-1)
        blocked[j]=k
    assert np.count_nonzero(blocked)>=len(v)
    seen=np.zeros(2**30,np.uint32)
    assert len(unique(seen,v['key'],len(v)))==len(v)
    ledger={}; blocks={}
    order=list(old)+[f'{i}-{k:02}.bin' for k in range(96) if k%4 for i in range(3)]
    assert len(set(order))==len(order)==288
    n=172*16384
    for a,fn in enumerate(order):
        pause()
        name=fn[:-4]; path=D/(name+'.json'); kpath=D/(name+'.keys')
        if a==72:
            extra=np.array(sorted({key(r['fen']) for r in test}),dtype=np.uint64)
            unique(seen,extra,len(extra))
        if path.exists():
            entry=load(path)
            rec=entry['rec']; block=entry['block']
            assert sha(kpath)==entry['keys'] and sha(B/block['file'])==block['zip']
            keys=np.fromfile(kpath,'<u8')
            assert len(keys)==n and len(unique(seen,keys,n))==n
        else:
            if fn in old:
                rec=old[fn]
                rows=np.fromfile(O/'data'/fn,dt)
                assert len(rows)==n and cache.digest(rows)==rec['sha256']
                assert len(unique(seen,rows['key'],n))==n
            else:
                srcp=R/'raw'/(name+'.json')
                deadline=time.time()+1800
                while not srcp.exists() or srcp.stat().st_size==0:
                    if time.time()>deadline:raise TimeoutError(name)
                    pause();time.sleep(3)
                src=load(srcp); raw=srcp.with_suffix('.binpack')
                assert src['sha256']==sha(raw) and src['stop_exclusive']-src['start']==raw.stat().st_size
                assert src['rev']==val['input']['rev'] and src['source']==old[fn[0]+'-00.bin']['input']['source']
                tmp=D/'scratch.tmp'
                log=subprocess.check_output([str(R/'thin.exe'),str(raw),str(tmp),str(D/(name+'.tsv')),str(n+850000),'0'])
                counts=list(map(int,log.split()))
                assert counts[-1]==0 and counts[1]*80==tmp.stat().st_size,counts
                srcrows=np.fromfile(tmp,dt);tmp.unlink()
                ids=unique(seen,srcrows['key'],n)
                assert len(ids)==n,(fn,len(ids),counts)
                rows=srcrows[ids];del srcrows
                assert (rows['result']*rows['score'].astype(float)).mean()>30
                rec=dict(file=fn,count=n,input=src,sha256=cache.digest(rows),removed_until_quota=int(ids[-1]+1-n),
                   decoded_counts=counts,black=int(rows['stm'].sum()),result_ldw=np.bincount(rows['result']+1,minlength=3).tolist(),
                   score_quantiles=np.quantile(rows['score'],[.01,.1,.5,.9,.99]).tolist(),
                   piece_counts=np.bincount((rows['pcs']!=768).sum(1),minlength=33).tolist())
                del ids
            assert not len(check(rows,blocked)),fn
            rows['key'].tofile(kpath)
            x=np.ascontiguousarray(rows.view('<i2').reshape(n,40)[:,4:])
            del rows
            packed=z.ZstdCompressor(level=1,write_checksum=True).compress(x)
            out=B/(fn+'.zst')
            out.write_bytes(packed)
            block=dict(file=out.name,source=rec['sha256'],length=len(packed),size=x.nbytes,zip=cache.digest(packed),plain=cache.digest(x))
            del packed
            assert np.array_equal(cache.read(block),x)
            del x
            put(path,dict(rec=rec,block=block,keys=sha(kpath)))
        assert rec['file']==fn and rec['count']==n and rec['sha256']==block['source']
        if fn in old:assert old[fn]==rec
        ledger[fn]=rec;blocks[fn]=block
        print(a+1,fn,rec['removed_until_quota'],time.strftime('%H:%M:%S'),flush=True)
    train=[ledger[f'{i}-{k:02}.bin'] for k in range(96) for i in range(3)]
    for i in range(3):
        stream=[r['input'] for r in train[i::3]]
        assert all(x['stop_exclusive']<=y['start'] for x,y in zip(stream,stream[1:]))
    assert sum(r['count'] for r in train)==811597824
    put(D/'manifest.json',dict(validation=val,train=train,positions=n*288,decoder=sha('thin.exe'),src=sha('thin.cpp'),builder=sha('prepare.py')))
    put(F/'blocks.json',blocks)
    put(R/'audit.json',dict(manifest=sha(D/'manifest.json'),test=sha('test.json'),train=n*288,validation=len(v),test_rows=len(test),train_val_overlap=0,train_test_overlap=0,original_shards=72))
    print('Prepared',n*288,flush=True)
if __name__=='__main__':main()

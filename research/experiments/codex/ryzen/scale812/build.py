"""Make equal-sized shards from complete pinned slices. No torch and no training."""
from pathlib import Path
import json,hashlib,time,sys,subprocess,shutil,os
import numpy as np
from numba import njit
from calibrate import dt
R=Path(__file__).resolve().parent
os.chdir(R)
dst=R/'data'
dst.mkdir(exist_ok=True)
def sha(p):
    with open(p,'rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
@njit
def unique(table,keys,limit):
    out=np.empty(limit,dtype=np.int64)
    mask=len(table)-1
    n=0
    for i in range(len(keys)):
        k=keys[i]
        j=np.int64(k & np.uint64(mask))
        tag=np.uint32(k>>np.uint64(32))
        if tag==0:continue
        while table[j] and table[j]!=tag:
            j=(j+1)&mask
        if table[j]:continue
        table[j]=tag
        out[n]=i
        n+=1
        if n==limit:break
    return out[:n]

def main():
    table=np.zeros(2**29,np.uint32)
    ledger=[]
    order=['3-00']+[f'{i}-{k:02}' for k in range(0,96,4) for i in range(3)]
    for name in order:
        n=262144 if name=='3-00' else 172*16384
        raw=Path('raw')/(name+'.binpack')
        info=raw.with_suffix('.json')
        deadline=time.monotonic()+600
        while not info.exists():
            if time.monotonic()>deadline:raise TimeoutError(name)
            time.sleep(5)
        src=json.loads(info.read_bytes())
        assert src['sha256']==sha(raw) and src['stop_exclusive']-src['start']==raw.stat().st_size
        part=dst/(name+'.bin')
        meta=dst/(name+'.json')
        if meta.exists():
            record=json.loads(meta.read_bytes())
            assert record['file']==part.name and record['sha256']==sha(part) and record['input']==src
            a=np.memmap(part,mode='r',dtype=dt)
            assert len(a)==n and len(unique(table,a['key'],n))==n
            del a
        else:
            assert shutil.disk_usage(dst).free>32*2**30
            temp=dst/'scratch.tmp'
            log=subprocess.check_output(['thin.exe',str(raw),str(temp),str(dst/(name+'.tsv')),str(n+500000),str(300000 if name.endswith('-00') else 0)]).decode()
            counts=list(map(int,log.split()))
            assert counts[-1]==0 and counts[1]*80==temp.stat().st_size,counts
            a=np.memmap(temp,mode='r',dtype=dt)
            indices=unique(table,a['key'],n)
            assert len(indices)==n,(name,len(indices))
            rows=a[indices]
            del a
            assert np.all(rows['stm']<=1) and np.max(abs(rows['score']))<=3000
            assert np.all(rows['kings']<64) and np.max(abs(rows['result']))<=1
            assert (rows['result']*rows['score'].astype(np.float64)).mean()>30
            rows.tofile(part.with_suffix('.part'))
            part.with_suffix('.part').replace(part)
            record=dict(file=part.name,sha256=sha(part),input=src,count=n,removed_until_quota=int(indices[-1]+1-n),
                        decoded_counts=counts,black=int(rows['stm'].sum()),result_ldw=np.bincount(rows['result']+1,minlength=3).tolist(),
                        score_quantiles=np.quantile(rows['score'],[.01,.1,.5,.9,.99]).tolist(),
                        piece_counts=np.bincount((rows['pcs']!=768).sum(1),minlength=33).tolist())
            del rows,indices
            temp.unlink()
            meta.write_text(json.dumps(record,indent=2))
        ledger.append(record)
        print(name,n,record['removed_until_quota'],record['score_quantiles'],flush=True)
    summary=dict(validation=ledger[0],train=ledger[1:],positions=sum(x['count'] for x in ledger[1:]),
                 decoder=sha('thin.exe'),src=sha('thin.cpp'),builder=sha('build.py'))
    (dst/'manifest.json').write_text(json.dumps(summary,indent=2))
    print('done',summary['positions'])
if __name__=='__main__':main()


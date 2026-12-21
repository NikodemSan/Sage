"""Draw from windows with no byte overlap with the source audit or original training."""
from config import *
import acquire as audit
from subprocess import check_output
from concurrent.futures import ThreadPoolExecutor
import shutil


def ranges():
    meta=audit.summary()
    m=read(OLD/'data/manifest.json')
    previous=read(A/'ranges.json')+[v['input'] for v in m['train']]+[m['validation']['input']]
    new=[]
    for i in range(36):
        for arm,j in [('original',i%3),('t80',3)]:
            f=meta[audit.NAMES[j]]
            size=f['size']
            source=f['rfilename']
            if j==3:
                center=(4*i+1)*size//144
            else:
                ys=sorted([x['input'] for x in m['train'] if x['input']['source']==source],
                          key=lambda x:x['start'])
                k=3+8*(i//3)
                center=(ys[k]['stop_exclusive']+ys[k+1]['start'])//2
            start=center-audit.WIDTH//2
            stop=start+audit.WIDTH
            assert 0<=start<stop<=size
            assert all(stop<=y['start'] or start>=y['stop_exclusive'] for y in previous+new
                       if source==y['source'])
            x=dict(arm=arm,i=i,id=f'{arm}-{i:02}',source=source,size=size,rev=audit.REV,
                   start=start,stop_exclusive=stop,cap=CAP)
            new.append(x)
    assert len(new)==72 and len({x['id'] for x in new})==len(new)
    return new


def acquire(x):
    base=AREA/x['id']
    base.mkdir(parents=True,exist_ok=True)
    raw=base/'frame.binpack'
    data=base/'accepted.bin'
    sample=base/'sample.tsv'
    rec=base/'acquired.json'
    if rec.exists():
        r=read(rec)
        assert r['spec']==x
        for f in [raw,data,sample]:
            checked(f,r[f.name])
        return r
    buf=audit.download(x)
    first,end,n=audit.chunks(buf)
    raw.write_bytes(buf[first:end])
    counts=list(map(int,check_output([str(BASE/'probe.exe'),str(raw),str(data),str(sample),
                                      str(x['cap'])],timeout=180).split()))
    assert len(counts)==7 and 0<counts[1]<=CAP and sum(counts[1:])==counts[0]
    assert data.stat().st_size==counts[1]*80
    r=dict(spec=x,whole_range_sha256=hashlib.sha256(buf).hexdigest(),
           aligned_start=x['start']+first,aligned_stop=x['start']+end,chunks=n,
           counts=counts,**{f.name:sha(f) for f in [raw,data,sample]})
    put(rec,r)
    print(x['id'],counts[1],flush=True)
    return r


if __name__=='__main__':
    check_inputs()
    xs=ranges()
    put(R/'ranges.json',xs)
    if sys.argv[1:]==['--fetch']:
        assert shutil.disk_usage(R).free>18*2**30
        with ThreadPoolExecutor(2) as pool:
            put(R/'acquired.json',list(pool.map(acquire,xs)))
    else:
        assert not sys.argv[1:]
        print(len(xs),'windows frozen. No data downloaded.')

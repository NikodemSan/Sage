"""Freeze the ranges before sampling. Keep the training corpus out of Git."""
from paths import *
import struct
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from subprocess import check_output

WIDTH=8*1024**2
LIMIT=524288


def plan():
    meta=summary()
    m=read(checked(OLD/'data/manifest.json',MANIFEST))
    ranges=[]
    for i in range(12):
        for arm,j in [('original',i%3),('t80',3)]:
            f=meta[NAMES[j]]
            size=f['size']
            if j==3:
                center=(2*i+1)*size//24
            else:
                xs=sorted([a['input'] for a in m['train'] if a['input']['source']==f['rfilename']],
                          key=lambda a:a['start'])
                assert len(xs)==96 and all(a['rev']==REV for a in xs)
                k=6+8*i
                center=(xs[k]['stop_exclusive']+xs[k+1]['start'])//2
                assert xs[k]['stop_exclusive']+WIDTH//2<center<xs[k+1]['start']-WIDTH//2
            start=center-WIDTH//2
            end=start+WIDTH
            assert 0<=start<end<=size
            assert all(end<=x['start'] or start>=x['stop_exclusive'] for x in ranges
                       if x['source']==f['rfilename'])
            ranges.append(dict(arm=arm,i=i,id=f'{arm}-{i:02}',source=f['rfilename'],size=size,
                               rev=REV,start=start,stop_exclusive=end,cap=LIMIT))
    return ranges


def download(x):
    start=x['start']
    last=x['stop_exclusive']-1
    url='https://huggingface.co/datasets/official-stockfish/master-binpacks/resolve/'+REV+'/'+x['source']
    for attempt in range(4):
        try:
            req=urllib.request.Request(url,headers={'Range':f'bytes={start}-{last}'})
            with urllib.request.urlopen(req,timeout=75) as response:
                assert response.status==206 and response.geturl().startswith('https://')
                assert response.headers['Content-Range']==f"bytes {start}-{last}/{x['size']}"
                data=response.read(WIDTH+1)
            assert len(data)==WIDTH
            return data
        except Exception as exc:
            print('retry',x['id'],type(exc).__name__,getattr(exc,'code',None),flush=True)
            if attempt==3:
                raise RuntimeError('Range unavailable '+x['id']) from None
            time.sleep(2**attempt)


def chunks(data):
    p=first=data.index(b'BINP')
    count=0
    while p+8<=len(data):
        assert data[p:p+4]==b'BINP'
        n=struct.unpack_from('<I',data,p+4)[0]
        assert 34<=n<=2**24
        if p+8+n>len(data):
            break
        count+=1
        p+=8+n
    assert count
    return first,p,count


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
    buf=download(x)
    first,end,n=chunks(buf)
    raw.write_bytes(buf[first:end])
    counts=list(map(int,check_output([str(BASE/'probe.exe'),str(raw),str(data),str(sample),
                                      str(LIMIT)],timeout=180).split()))
    assert len(counts)==7 and 0<counts[1]<=LIMIT
    assert data.stat().st_size==counts[1]*80
    r=dict(spec=x,whole_range_sha256=hashlib.sha256(buf).hexdigest(),
           aligned_start=x['start']+first,aligned_stop=x['start']+end,chunks=n,
           counts=counts,**{f.name:sha(f) for f in [raw,data,sample]})
    put(rec,r)
    print(x['id'],n,counts[1],flush=True)
    return r


if __name__=='__main__':
    pinned_tools()
    rs=plan()
    put(ROOT/'ranges.json',rs)
    if sys.argv[1:]==['--fetch']:
        with ThreadPoolExecutor(2) as pool:
            put(ROOT/'acquired.json',list(pool.map(acquire,rs)))
    else:
        assert not sys.argv[1:]
        print('Prepared',len(rs),'ranges. No data downloaded.')

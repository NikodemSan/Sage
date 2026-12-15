"""Bounded, revision-pinned samples, retaining complete BINP chunks only."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import urllib.request,json,hashlib,time,struct,sys,shutil
R=Path(__file__).resolve().parent
d=R/'raw'
d.mkdir(exist_ok=True)
meta=json.loads((R/'master-binpacks.json').read_bytes())
assert meta['sha']=='1e095a758c630bc58d0b6dac4da44fcd38ac89c2'
files={f['rfilename']:f for f in meta['siblings']}
names=['data_pv-2_diff-100_nodes-5000','multinet_pv-2_diff-100_nodes-5000','nodes5000pv2_UHO','wrongIsRight_nodes5000pv2']
def fetch(item):
    i,k=item
    f=files[names[i]+'.binpack']
    base=d/f'{i}-{k:02}'
    out=base.with_suffix('.binpack')
    info=base.with_suffix('.json')
    if out.exists() and info.exists():
        assert hashlib.sha256(out.read_bytes()).hexdigest()==json.loads(info.read_bytes())['sha256']
        return
    url='https://huggingface.co/datasets/official-stockfish/master-binpacks/resolve/'+meta['sha']+'/'+f['rfilename']
    n=64*1024**2
    start=int((k+.35)*(f['size']-n)/96) if i!=3 else f['size']//2
    for attempt in range(6):
        try:
            assert shutil.disk_usage(d).free>60*1024**3
            req=urllib.request.Request(url,headers={'Range':f'bytes={start}-{start+n-1}'})
            with urllib.request.urlopen(req,timeout=90) as resp:
                assert resp.status==206 and resp.headers['Content-Range']==f"bytes {start}-{start+n-1}/{f['size']}"
                buf=resp.read(n+1)
            assert len(buf)==n
            a=buf.index(b'BINP')
            p=a
            chunks=0
            while p+8<=n:
                assert buf[p:p+4]==b'BINP'
                sz=struct.unpack_from('<I',buf,p+4)[0]
                assert 34<=sz<=2**24
                if p+8+sz>n:break
                p+=8+sz
                chunks+=1
            assert chunks>=30
            data=buf[a:p]
            record=dict(source=f['rfilename'],rev=meta['sha'],start=start+a,stop_exclusive=start+p,chunks=chunks,sha256=hashlib.sha256(data).hexdigest())
            tmp=base.with_suffix('.part')
            tmp.write_bytes(data)
            tmp.replace(out)
            info.write_text(json.dumps(record,indent=2))
            print(base.name,chunks,len(data),flush=True)
            return
        except Exception as ex:
            print(base.name,type(ex).__name__,str(ex)[:100],flush=True)
            if attempt==5: raise
            time.sleep(2**attempt)
if __name__=='__main__':
    count=int(sys.argv[1])
    assert count in [1,6,12,24,48,96]
    todo=[(i,k) for k in range(0,96,96//count) for i in range(3) if k%4]
    with ThreadPoolExecutor(3) as pool:list(pool.map(fetch,todo))


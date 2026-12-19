"""Download a single compressed range for format checks. Python 3.12 via sibling training venv."""
import hashlib,json,os,sys,urllib.request,time
from pathlib import Path
R=Path(__file__).resolve().parent
url='https://database.lichess.org/lichess_db_eval.jsonl.zst'
size=22553228074
etag='"6b0fc34a-54046f32a"'
N=8*1024**2
dest=R/'sample.zstpart'
def sha(x):return hashlib.sha256(x).hexdigest()
def save(p,x):p.open('x',encoding='utf-8').write(json.dumps(x,indent=2,sort_keys=True)+'\n')
def read(p):return json.loads(p.read_text('utf-8'))
def get():
    assert not dest.exists()
    req=urllib.request.Request(url,headers={'Range':f'bytes=0-{N-1}','If-Range':etag,'Accept-Encoding':'identity'})
    t=time.monotonic()
    with urllib.request.urlopen(req,timeout=50) as res:
        assert res.status==206 and res.headers['Content-Range']==f'bytes 0-{N-1}/{size}',res.status
        assert res.headers['ETag']==etag and int(res.headers['Content-Length'])==N
        payload=res.read(N+1)
        assert len(payload)==N
        metadata={k:res.headers[k] for k in ['Content-Range','Content-Length','Last-Modified','ETag']}
    dest.open('xb').write(payload)
    save(R/'sample.json',dict(url=url,headers=metadata,sha256=sha(payload),seconds=time.monotonic()-t,python=sys.version))
def lines():
    import zstandard as z
    data=dest.read_bytes()
    assert sha(data)==read(R/'sample.json')['sha256']
    carry=b''
    with z.ZstdDecompressor(max_window_size=128*1024**2).stream_reader(data,read_across_frames=True) as r:
        while chunk:=r.read(1024**2):
            a=(carry+chunk).split(b'\n')
            carry=a.pop()
            yield from a
if __name__=='__main__':
    if not dest.exists():get()
    a=next(lines())
    obj=json.loads(a)
    print({key:type(value).__name__ for key,value in obj.items()},obj['evals'][0].keys(),obj['evals'][0]['pvs'][0].keys())
    print('complete lines',sum(1 for s in lines()))

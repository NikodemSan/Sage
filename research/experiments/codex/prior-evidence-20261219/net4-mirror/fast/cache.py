"""Lossless compact disk cache, optional for replay. Verify every decompressed row against original bytes at construction."""
from pathlib import Path
import hashlib,json,time
from concurrent.futures import ThreadPoolExecutor
import zstandard as z
import numpy as np
H=Path(__file__).resolve().parent
def digest(x):return hashlib.sha256(x).hexdigest()
def read(rec):
    data=(H.parent.parent/'net4-data-rebuild/fast/blocks'/rec['file']).read_bytes()
    if len(data)!=rec['length'] or digest(data)!=rec['zip']:raise ValueError(rec['file'])
    a=z.ZstdDecompressor().decompress(data,max_output_size=rec['size'])
    if len(a)!=rec['size'] or digest(a)!=rec['plain']:raise ValueError(rec['file'])
    return np.frombuffer(a,dtype='<i2').reshape(-1,36)
def create(rec):
    data=np.fromfile(H.parent/'data'/rec['file'],dtype='<i2').reshape(-1,40)
    assert len(data)==rec['count'] and digest(data)==rec['sha256']
    a=np.ascontiguousarray(data[:,4:])
    packed=z.ZstdCompressor(level=1,write_checksum=True).compress(a)
    fn=rec['file']+'.zst'
    out=H/'blocks'/fn
    out.with_suffix('.tmp').write_bytes(packed)
    out.with_suffix('.tmp').replace(out)
    result=dict(file=fn,source=rec['sha256'],length=len(packed),size=a.nbytes,zip=digest(packed),plain=digest(a))
    assert np.array_equal(read(result),data[:,4:])
    return result
if __name__=='__main__':
    (H/'blocks').mkdir(exist_ok=True)
    m=json.loads((H.parent/'data/manifest.json').read_bytes())
    out={}
    s=time.monotonic()
    with ThreadPoolExecutor(2) as pool:
        for rec,r in zip(m['train'],pool.map(create,m['train'])):
            out[rec['file']]=r
            print(r['file'],r['length'],int(time.monotonic()-s),flush=True)
    (H/'blocks.json').write_text(json.dumps(out,indent=2))

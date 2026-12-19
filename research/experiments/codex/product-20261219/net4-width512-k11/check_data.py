"""Recheck the original cache without decoding or modifying the source dataset."""
from pathlib import Path
import json, hashlib, time
base=Path(__file__).resolve().parent
src=base.parent/'net4-scale812'
def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def main():
    then=time.time()
    m=src/'data/manifest.json'
    b=base/'fast/blocks.json'
    assert sha(m)=='da9eab5778a918329345942b50718a91c6bd5483861ebd724af333bc7db3bea0'
    assert sha(b)=='5256dccedf624f20adfc0dffb43d250416ab59d575b7d1b1f42b1dbe15a9a91d'
    rec=json.loads(m.read_bytes())
    blocks=json.loads(b.read_bytes())
    val=rec['validation']
    assert sha(m.parent/val['file'])==val['sha256']
    assert len(blocks)==len(rec['train'])==288
    total=0
    for i,r in enumerate(rec['train']):
        item=blocks[r['file']]
        assert item['source']==r['sha256']
        p=src/'fast/blocks'/item['file']
        assert p.stat().st_size==item['length'] and sha(p)==item['zip'], p.name
        total+=r['count']
        if (i+1)%48==0:print(i+1,round(time.time()-then),flush=True)
    assert total==rec['positions']==811597824
    (base/'cache-check.json').write_text(json.dumps(dict(manifest=sha(m),blocks=sha(b),positions=total,
        shards=len(blocks),validation=val['sha256'],elapsed=time.time()-then),indent=2))
if __name__=='__main__':main()

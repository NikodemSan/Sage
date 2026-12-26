"""Extend the existing position exclusions without looking at any match result."""
import json
import hashlib
from pathlib import Path

R=Path(__file__).resolve().parent
V=R.parent/'net4-next-validation'
F=R.parent/'net4-product-integer-rematch'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
read=lambda p:json.loads(p.read_bytes())
key=lambda fen:' '.join(fen.split()[:4])

def write(name,b):
    p=R/name
    if not p.exists():
        with p.open('xb') as out:
            out.write(b)
    assert p.read_bytes()==b

def main():
    old=V/'previous.json'
    prior=V/'confirmation/opening-audit.json'
    assert sha(old)=='f43a59bd45862b02ed76e53e172cf22a2f62c065d4934f1056ab79ad30bcde19'
    assert sha(prior)=='9343b9aed00ab0be210e74d8ebc08c4598feb1008feb7962a1041e1f2491755e'
    seen=set(read(old)['excluded'])
    assert len(seen)==6519 and seen==set(read(prior)['excluded'])
    starts={key(a['fen']) for a in read(prior)['audit']}
    assert len(starts)==480 and seen.isdisjoint(starts)
    seen.update(starts)
    fast=set()
    hashes=['3da3c316a1dfc3bb77208c6abb6454dfebafc746141ae3ff06f077774df4a515',
            '5edbc39eb6d1ddc487050342ef4a424931ae16eb7bb103d2c540b0376d569c3b']
    for half,pin in zip(('first','second'),hashes,strict=True):
        plan=F/half/'evidence/plan.json'
        assert sha(plan)==pin
        fast.update(key(g['fen']) for lane in read(plan)['schedule'].values() for g in lane)
    assert len(fast)==300 and fast<=seen
    record=dict(previous=sha(old),prior_audit=sha(prior),fast_plans=hashes,
                excluded=sorted(seen),fast_starts_already_excluded=len(fast))
    write('previous.json',(json.dumps(record,sort_keys=True,indent=1)+'\n').encode())
    for f in ['sources.json','twic1605g.zip','twic1606g.zip']:
        write(f,(V/f).read_bytes())
    for f,h in [('select_starts.py','f593a15151f10b88a4d06494088700826092f1c0b65c8654da3dc71550d7df0b'),
                ('verify.py','983d2510f6f8194e20e8a51402173568315a62c16b20d0235fc43d89574237cb')]:
        assert sha(V/f)==h
        code=(V/f).read_bytes().replace(sha(old).encode(),sha(R/'previous.json').encode())
        assert code.count(b'==6519')==1
        write(f,code.replace(b'==6519',b'==6999'))
    print('Excluded',len(seen),'including',len(fast),'screen positions. No results used.')

if __name__=='__main__':
    main()

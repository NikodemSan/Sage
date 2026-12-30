"""Derive a fully disjoint reserve using only the prior opening audit."""
from pathlib import Path
import json,hashlib
R=Path(__file__).resolve().parent
OLD=R.parent/'net4-product-pause-reserve'
SEED=30122611
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_bytes())
def write(name,b):
    f=R/name
    if f.exists():assert f.read_bytes()==b
    else:
        with f.open('xb') as out:out.write(b)
def main():
    assert __debug__
    assert sha(OLD/'sha256.json')=='a366413cc69bb2a3587affde9819d34d1ffaa2551d42e74fb9e2dded6bbc32d4'
    pin=read(OLD/'sha256.json')
    for n in ('select_starts.py','verify.py','previous.json','confirmation/opening-audit.json','sources.json'):
        assert sha(OLD/n)==pin[n]
    panel=read(OLD/'confirmation/opening-audit.json')
    existing=set(panel['excluded'])
    assert len(existing)==10059
    for row in panel['audit']:
        k=' '.join(row['fen'].split()[:4])
        assert k not in existing
        existing.add(k)
    assert len(existing)==10539
    rec=dict(prior=pin['confirmation/opening-audit.json'],excluded=sorted(existing))
    write('previous.json',(json.dumps(rec,indent=2,sort_keys=True)+'\n').encode())
    for file in ['select_starts.py','verify.py']:
        b=(OLD/file).read_bytes().decode('utf-8-sig')
        assert b.count('10059')==1
        if file=='select_starts.py':
            assert b.count('30122601')==1 and b.count(pin['previous.json'])==1
            b=b.replace('30122601',str(SEED)).replace(pin['previous.json'],sha(R/'previous.json'))
        b=b.replace('10059','10539')
        compile(b,file,'exec')
        write(file,b.encode())
    write('sources.json',(OLD/'sources.json').read_bytes())
    for n,src in read(R/'sources.json').items():
        assert n in ('twic1607g.zip','twic1608g.zip') and src['sha256']==pin[n]==sha(OLD/n)
        write(n,(OLD/n).read_bytes())
    print('Retired',len(existing),'boards. Exclusions',sha(R/'previous.json'))
if __name__=='__main__':main()

"""Derive a fully disjoint reserve using only the prior opening audit."""
from pathlib import Path
import json,hashlib
R=Path(__file__).resolve().parent
OLD=R.parent/'net4-product-policy-reserve'
SEED=29122681
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_bytes())
def write(name,b):
    f=R/name
    if f.exists():assert f.read_bytes()==b
    else:
        with f.open('xb') as out:out.write(b)
def main():
    assert __debug__
    pin=read(OLD/'sha256.json')
    for n,h in {'select_starts.py':'b579b2b89bdd8790f0e17222eca37541720b5c4e5b6a5265e0a218f4ee9562a5',
                'previous.json':'900e52ec1d945ad4bec626b20d520c620ce8b637c0a3d1bb1b6b45e15df8b3ce',
                'confirmation/opening-audit.json':'57962ce9d6771f9c526938487329cbb3a5334556549b6ed9a9f20f8df68ff060',
                'sources.json':'bfd74d0c875a98f6c94e4d6df59d745e206575583436743c1c4524e50c2bf10c',
                'verify.py':'8d3328cacbf77e303c46e8f11655cbc421cbe6a5bb19459f1c3926e5ff0d92bf'}.items():
        assert sha(OLD/n)==h==pin[n]
    panel=read(OLD/'confirmation/opening-audit.json')
    existing=set(panel['excluded'])
    assert len(existing)==9039
    for row in panel['audit']:
        k=' '.join(row['fen'].split()[:4])
        assert k not in existing
        existing.add(k)
    assert len(existing)==9519
    rec=dict(prior=pin['confirmation/opening-audit.json'],excluded=sorted(existing))
    write('previous.json',(json.dumps(rec,indent=2,sort_keys=True)+'\n').encode())
    for file in ['select_starts.py','verify.py']:
        b=(OLD/file).read_bytes().decode('utf-8-sig')
        assert b.count('9039')==1
        if file=='select_starts.py':
            assert b.count('29122671')==1 and b.count(pin['previous.json'])==1
            b=b.replace('29122671',str(SEED)).replace(pin['previous.json'],sha(R/'previous.json'))
        b=b.replace('9039','9519')
        compile(b,file,'exec')
        write(file,b.encode())
    write('sources.json',(OLD/'sources.json').read_bytes())
    for n,src in read(R/'sources.json').items():
        assert n in ('twic1607g.zip','twic1608g.zip') and src['sha256']==pin[n]==sha(OLD/n)
        write(n,(OLD/n).read_bytes())
    print('Retired',len(existing),'boards. Exclusions',sha(R/'previous.json'))
if __name__=='__main__':main()

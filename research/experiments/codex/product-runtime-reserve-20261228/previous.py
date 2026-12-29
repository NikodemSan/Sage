"""Derive exclusions and regenerate the selection protocol from its immediate parent."""
import hashlib,json
from pathlib import Path
R=Path(__file__).resolve().parent
P=R.parent/'net4-product-direct-reserve'
digest=lambda b:hashlib.sha256(b).hexdigest()
def write(name,b):
    if isinstance(b,str):b=b.encode()
    if name.endswith('.py'):compile(b,name,'exec')
    if (R/name).exists():assert (R/name).read_bytes()==b
    else:(R/name).open('xb').write(b)

parent=P/'confirmation/opening-audit.json'
old=parent.read_bytes()
assert digest(old)=='598cf407a01331ebcbbef6996deb1017cbf2e578f3bc47e6554ee990d3264386'
d=json.loads(old)
before=d['excluded']
add=[' '.join(r['fen'].split()[:4]) for r in d['audit']]
all_keys=sorted(set(before+add))
assert len(before)==8019 and len(add)==540 and len(all_keys)==8559
out=dict(source=digest(old),additional=len(add),excluded=all_keys)
b=(json.dumps(out,sort_keys=True,separators=(',',':'))+'\n').encode()
write('previous.json',b)
for n in ['select_starts.py','verify.py']:
    code=(P/n).read_text()
    assert code.count('==8019')==1
    code=code.replace('==8019','==8559')
    if n=='select_starts.py':
        assert code.count('SEED=28122645')==1
        code=code.replace('SEED=28122645','SEED=28122665')
        assert code.count(d['prior'])==1
        code=code.replace(d['prior'],digest(b))
    write(n,code)
print(digest(b))

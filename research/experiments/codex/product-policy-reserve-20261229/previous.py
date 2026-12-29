"""Freeze the entire graded parent and prepare a fresh, deterministic panel."""
import hashlib,json,zipfile
from pathlib import Path
R=Path(__file__).resolve().parent
P=R.parent/'net4-product-runtime-reserve'
digest=lambda b:hashlib.sha256(b).hexdigest()

def write(name,b):
    if isinstance(b,str):b=b.encode()
    if name.endswith('.py'):compile(b,name,'exec')
    if (R/name).exists():assert (R/name).read_bytes()==b
    else:(R/name).write_bytes(b)

old=(P/'confirmation/opening-audit.json').read_bytes()
assert digest(old)=='0c89f6c1c859cc8b1e7b7f81ebe1323fe01f4b55cafdb9e7a4ae7a7ac2f4369f'
d=json.loads(old)
before=d['excluded']
add=[' '.join(r['fen'].split()[:4]) for r in d['audit']]
all_keys=sorted(set(before+add))
assert len(before)==8559 and len(add)==480 and len(all_keys)==9039
out=dict(source=digest(old),additional=len(add),excluded=all_keys)
b=(json.dumps(out,sort_keys=True,separators=(',',':'))+'\n').encode()
write('previous.json',b)
sources={}
for issue,n in [(1607,10597),(1608,6245)]:
    name=f'twic{issue}g.zip'
    pgn=f'twic{issue}.pgn'
    data=(R/name).read_bytes()
    with zipfile.ZipFile(R/name) as z:
        assert z.getinfo(pgn).file_size<100_000_000
        rows=z.read(pgn).count(b'[Event ')
        assert rows==n,(name,rows,n)
    sources[name]=dict(url='https://theweekinchess.com/zips/'+name,games=n,size=len(data),sha256=digest(data),pgn=pgn)
write('sources.json',json.dumps(sources,indent=2)+'\n')
for name in ['select_starts.py','verify.py']:
    code=(P/name).read_text(encoding='utf8')
    changes={'==8559':'==9039'}
    if name=='select_starts.py':
        changes.update({'1605-06':'1607-08','SEED=28122665':'SEED=29122671',
                d['prior']:digest(b),'==16393':'==16842',
                'INPUTS='+repr(d['twic']):'INPUTS='+repr({k:v['sha256'] for k,v in sources.items()})})
    for a,c in changes.items():
        assert code.count(a)==1,a
        code=code.replace(a,c)
    write(name,code)
print(digest(b))
print(sources)

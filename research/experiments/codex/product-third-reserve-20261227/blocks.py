"""Extend the balanced validation stream past both complete opening audits."""
import ctypes
import hashlib
import importlib.util
import json
from collections import Counter
from pathlib import Path

R=Path(__file__).resolve().parent
P=R.parent/'net4-packed-holdout'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
read=lambda p:json.loads(p.read_bytes())
key=lambda f:' '.join(f.split()[:4])

def write(name,b):
    p=R/name
    if not p.exists():
        with p.open('xb') as out:
            out.write(b)
    assert p.read_bytes()==b

def record(name,obj):
    write(name,(json.dumps(obj,indent=1,sort_keys=True)+'\n').encode())

def main():
    assert ctypes.windll.kernel32.SetPriorityClass(ctypes.c_void_p(-1),0x4000)
    prev=P/'previous.json'
    audit=P/'confirmation/opening-audit.json'
    assert sha(prev)=='1878fd34d15145b009c41e9fd337c74622da010eae878064fec2a080b5ca32f1'
    assert sha(audit)=='6c9717394aad580070d22dadf4eeac33ff9abad2a3e66a262fadd20eadeae3d8'
    prior=read(prev)
    seen=set(prior['excluded'])
    block=read(audit)
    assert block['prior']==sha(prev) and len(seen)==6999 and seen==set(block['excluded'])
    new={key(r['fen']) for r in block['audit']}
    assert len(new)==len(block['audit'])==480 and seen.isdisjoint(new)
    assert prior['fast_starts_already_excluded']==300
    seen.update(new)
    assert len(seen)==7479
    record('previous.json',dict(previous=sha(prev),prior_audit=sha(audit),excluded=sorted(seen),
            fast_plans=prior['fast_plans'],fast_starts_already_excluded=300))
    for f in ('sources.json','twic1605g.zip','twic1606g.zip'):
        write(f,(P/f).read_bytes())
    for name,digest in [('select_starts.py','7bf66f421a09cf075a09a2b7b9a39b8d9764ddb70a089def4d6d707859296820'),
                        ('verify.py','f4a4767d8b569b349dd878ca7ef15441ad2d5d9eaf6b82eb6865a56313b51462')]:
        assert sha(P/name)==digest
        b=(P/name).read_bytes()
        assert b.count(b'==6999')==1 and b.count(sha(prev).encode())==(name=='select_starts.py')
        b=b.replace(b'==6999',b'==7479').replace(sha(prev).encode(),sha(R/'previous.json').encode())
        write(name,b)
    spec=importlib.util.spec_from_file_location('starts',R/'select_starts.py')
    m=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    assert m.exclude()==seen
    order=m.games()
    codes=Counter(r['code'] for r in m.stream(order,seen.copy(),True))
    data=dict(excluded=len(seen),games=len(order),candidates=sum(codes.values()),eco_codes=len(codes),
              maximum_after_eco_cap_before_grading=sum(min(3,c) for c in codes.values()),
              pins={f:sha(R/f) for f in ('blocks.py','previous.json','select_starts.py','verify.py','sources.json')})
    print(data)
    record('availability.json',data)

if __name__=='__main__':
    main()

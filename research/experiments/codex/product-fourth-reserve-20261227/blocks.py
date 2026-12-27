"""Extend the balanced validation stream past the first three opening audits."""
import ctypes
import hashlib
import importlib.util
import json
from collections import Counter
from pathlib import Path

R=Path(__file__).resolve().parent
P=R.parent/'net4-product-third-reserve'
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
    assert sha(prev)=='f6218f84fc6bd959e91618835362363fd277a55dc966335b4f4a2f9c6a55a844'
    assert sha(audit)=='dc9050cbac1b14158a52a0be7643822c32e5f520428294be38339a77436234d5'
    prior=read(prev)
    seen=set(prior['excluded'])
    block=read(audit)
    assert block['prior']==sha(prev) and len(seen)==7479 and seen==set(block['excluded'])
    new={key(r['fen']) for r in block['audit']}
    assert len(new)==len(block['audit'])==540 and seen.isdisjoint(new)
    assert prior['fast_starts_already_excluded']==300
    seen.update(new)
    assert len(seen)==8019
    record('previous.json',dict(previous=sha(prev),prior_audit=sha(audit),excluded=sorted(seen),
            fast_plans=prior['fast_plans'],fast_starts_already_excluded=300))
    for f in ('sources.json','twic1605g.zip','twic1606g.zip'):
        write(f,(P/f).read_bytes())
    for name,digest in [('select_starts.py','e27ee65e8cf632d4354fd0a74bebee9310745eb4c3bb9d74deaf21a487865086'),
                        ('verify.py','ced28ed0c767ef8a4f54bc5f73808b530ea86f1306437b1531c9fbbbeddbc76f')]:
        assert sha(P/name)==digest
        b=(P/name).read_bytes()
        assert b.count(b'==7479')==1 and b.count(sha(prev).encode())==(name=='select_starts.py')
        b=b.replace(b'==7479',b'==8019').replace(sha(prev).encode(),sha(R/'previous.json').encode())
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

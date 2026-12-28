"""Extra pre-launch checks from the reconstructed private input directory."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
import hashlib
import json
import sys

R=Path(__file__).resolve().parent
D=R.parent

def read(p):
    return json.loads(p.read_bytes())

def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

assert __debug__
from combine import check_plans
check_plans()
m=R/'match'
sys.path.insert(0,str(m))
import referee
referee.self_test()
p=read(m/'evidence/plan.json')
h=sha(m/'evidence/plan.json')
assert h==read(R/'frozen.json')['plans'][0]
for u in ('first','second'):
 a=read(D/'net4-product-ordinal-inputs'/u/'evidence/plan.json')
 for k in ('files','source','weights','diagnostics','lanes','threads','import_limit_ms','dependencies'):
  assert a[k]==p[k],k
 fastkeys={' '.join(g['fen'].split()[:4]) for s in a['schedule'].values() for g in s}
 assert all(' '.join(g['fen'].split()[:4]) not in fastkeys for s in p['schedule'].values() for g in s)
for arm in p['files']:
 f=m/'engines'/arm
 assert b'zengine.budget(time_left_ms,500,board.ply())' in (f/'agent.py').read_bytes()
 print(arm,sum((f/x).stat().st_size for x in p['files'][arm]))
for i in ['0','2','4','6','8','10']:
 g=p['schedule'][i]
 assert len(g)==60 and sum(x['white']=='trial' for x in g[::2])==15
 assert all(x['fen']==y['fen'] and x['white']==y['black'] for x,y in zip(g[::2],g[1::2]))
print(p['timing'],h)

assert p['dependencies']['python'].startswith('3.12.10')
assert p['dependencies']['numpy']=='2.2.6' and p['dependencies']['numba']=='0.61.2'
assert sha(R/'qualification.json')==sha(D/'net4-product-ordinal-check'/'audit.json')
prev=D/'net4-product-direct-reserve'
assert sha(prev/'previous.json')=='f0dd1c0f0e70392ca704022f2cb6461c7483a0b20d00268223816c5dad89bdd6'
key=lambda row:' '.join(row['fen'].split()[:4])
exclude=set(read(prev/'previous.json')['excluded'])
panel=read(R/'opening-audit.json')
assert len(exclude)==8019 and set(panel['excluded'])==exclude
assert not exclude.intersection(key(row) for row in panel['audit'])
assert len({key(g) for lane in p['schedule'].values() for g in lane})==180
print('Prior board exclusions and unchanged engine inputs verified')

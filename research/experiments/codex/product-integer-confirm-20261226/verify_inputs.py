"""Extra pre-launch checks from the reconstructed private input directory."""
from pathlib import Path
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
 a=read(D/'net4-product-integer-rematch'/u/'evidence/plan.json')
 for k in ('files','source','weights','diagnostics','dependencies','lanes','threads','import_limit_ms'):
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

prev=D/'net4-product-integer-validation'
assert sha(prev/'match/evidence/plan.json')=='dc781e753b8982cc70518e18e4da70a0f5e609e78442cdcf07c08c33416e32c6'
assert sha(prev/'opening-audit.json')=='9343b9aed00ab0be210e74d8ebc08c4598feb1008feb7962a1041e1f2491755e'
previous=read(prev/'match/evidence/plan.json')
for k in ('files','source','weights','diagnostics','dependencies','lanes','threads','import_limit_ms','timing'):
    assert previous[k]==p[k],k
old=read(prev/'opening-audit.json')
key=lambda row:' '.join(row['fen'].split()[:4])
exclude=set(old['excluded'])|{key(row) for row in old['audit']}
panel=read(R/'opening-audit.json')
assert len(exclude)==6999 and set(panel['excluded'])==exclude
assert not exclude.intersection(key(row) for row in panel['audit'])
assert len({key(g) for lane in p['schedule'].values() for g in lane})==180
print('Prior board exclusions and unchanged engine inputs verified')

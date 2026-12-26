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

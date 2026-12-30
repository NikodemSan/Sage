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
fit=D/'net4-product-pawn-check'
inputs=read(fit/'inputs.json')
assert p['files']['control']==inputs['engines']['base']==read(D/'sage-ryzen-mainout'/'provenance.json')['file_sha256']
assert p['files']['trial']==inputs['engines']['trial']
assert p['question']=='Does the fourth pawn-coverage export against compact T13 score at least 183/360 points with paired randomization p <= 0.025?' and p['report'].endswith('Require all 360 games, at least 183 points and inclusive one-sided opening-pair randomization p <= 0.025.')
assert p['source']['main']=='001005a306affdb7a8cb5e812d93733856e4b15e'
assert p['diagnostics']=={'cold-trial-12.json':'7e8afb152498581b6fcb2b4b794725c521dc18c7eb02f5a108374af7c5946be8','decision.json':'09313d1ecf2c74e920a03803320ddde2192aded6f85c057fd467632dd992fa61','cold.py':'abcf9b0eaa738374e42f679458dd9d42a663c33f8314a73fc9c3d3f16cc1a2ad','oracle-trial-12.json':'954b445aa15819c96cd45e02147955644bebcced199aaf9799399b608658671b','resource_lane.py':'ffac39669e17b401e86031655a956ccdd0af10249460c0cfaea41f4eaf028714','build.py':'3e6fba99cfc39374955a9b1de98706ce454b14ed30f07b886dc3dd995426027c','PLAN.md':'d38a2e9c19e7135eaa4d60d1929ea8e991f3e247a9c9430f97325b1ec464a237','oracle.py':'669993173056a589994f978f831adf1047f5d3222d916a8a7bd0ec9a66557bca','play.py':'a464b1a7339c2e33b243cbb8c9de141a6bbd855bbafb82a9ac125652577f7454','inputs.json':'6540b3d742bcf6c0a3a4683f9fc741055b96969a7744b7b94b1dc00ba8db6842'}
assert all(sha(fit/k)==v for k,v in p['diagnostics'].items())
assert p['weights']==dict(control='b79b436f52db150db3ebed71172d80c88e9c16dee2babf6f78708534df212bd2',trial='3dd599836f939410a226616c0609137882a0cec6f7ed7538c8bcc9a03e971c2a')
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
assert sha(R/'qualification.json')==sha(D/'net4-product-pawn-check'/'decision.json')
prev=D/'net4-product-pawn-reserve'
assert sha(prev/'previous.json')=='7ffb8b5a303b5223ab61314505eedfcb9d0066acbd882e8bea8fb8a9292fdecd'
key=lambda row:' '.join(row['fen'].split()[:4])
exclude=set(read(prev/'previous.json')['excluded'])
panel=read(R/'opening-audit.json')
assert len(exclude)==10539 and set(panel['excluded'])==exclude
assert not exclude.intersection(key(row) for row in panel['audit'])
assert len({key(g) for lane in p['schedule'].values() for g in lane})==180
print('Prior board exclusions and unchanged engine inputs verified')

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
fit=D/'net4-product-new-ordinal-check'
inputs=read(fit/'inputs.json')
assert p['files']['control']==inputs['engines']['base']==read(D/'sage-ryzen-mainout'/'provenance.json')['file_sha256']
assert p['files']['trial']==inputs['engines']['trial']
assert p['question']=='Does substituting the ordinal weights in compact Packed T13 score at least 183/360 points with paired randomization p <= 0.025?' and p['report'].endswith('Require all 360 games, at least 183 points and inclusive one-sided opening-pair randomization p <= 0.025.')
assert p['source']['main']=='001005a306affdb7a8cb5e812d93733856e4b15e'
assert p['diagnostics']=={'inputs.json': '6f7fd470bf406b3d6c5075ae5f327a5d653f395e22c7489dd75d6b7fb16e15ab', 'decision.json': 'd532fff1a93ccf22449a93089bebdf87bad6fa2eacbc564f51a8b481d4eb1fd8', 'PLAN.md': '76781f195eb435796389f8116e30f30a05aa100f823e5410b99d4729c1a2adb4', 'build.py': '3e983f0513463bafebfb9acedd885c26fa5dc97820e330d674c557b97df183e4', 'oracle.py': '91ba4185bb3a36df7307873227db9ccba82a69f6a161e23a35df080fb1693e62', 'play.py': 'a464b1a7339c2e33b243cbb8c9de141a6bbd855bbafb82a9ac125652577f7454', 'cold.py': 'f6cbf076b68edf3118c7d5da3975c947731d2a4a4a6ac4b7a3db9e056a2394b2', 'resource_lane.py': 'ffac39669e17b401e86031655a956ccdd0af10249460c0cfaea41f4eaf028714', 'cold-trial-12.json': '2747fe64a36efe9f5cf91c795cdd0a19bb29628ffe9d023387dfd16f1a76fcc5', 'oracle-trial-12.json': 'edee748fcdf5ce842b78761b705ceb7f01ee9bd8024617f73c5e7891dcc0c5ec'}
assert all(sha(fit/k)==v for k,v in p['diagnostics'].items())
assert p['weights']==dict(control='b79b436f52db150db3ebed71172d80c88e9c16dee2babf6f78708534df212bd2',trial='513a9b172dd1f2e5713b5a1e8593eee1cecbd366be0377b81ebac46dad1b0842')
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
assert sha(R/'qualification.json')==sha(D/'net4-product-new-ordinal-check'/'decision.json')
prev=D/'net4-product-new-ordinal-reserve'
assert sha(prev/'previous.json')=='0507ece3c2359d12ff20a228f38742ec9ceb36e5262dc31cb5ec292caf1ce93c'
key=lambda row:' '.join(row['fen'].split()[:4])
exclude=set(read(prev/'previous.json')['excluded'])
panel=read(R/'opening-audit.json')
assert len(exclude)==9519 and set(panel['excluded'])==exclude
assert not exclude.intersection(key(row) for row in panel['audit'])
assert len({key(g) for lane in p['schedule'].values() for g in lane})==180
print('Prior board exclusions and unchanged engine inputs verified')

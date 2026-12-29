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
fit=D/'net4-product-policy-cost'
inputs=read(fit/'inputs.json')
assert p['files']['control']==inputs['engines']['base']==read(D/'sage-ryzen-mainout'/'provenance.json')['file_sha256']
assert p['files']['trial']==inputs['engines']['d6']
assert p['question']=='Does adding the quiet policy from depth 6 to compact Packed T13 score at least 183/360 points with paired randomization p <= 0.025?' and p['report'].endswith('Require all 360 games, at least 183 points and inclusive one-sided opening-pair randomization p <= 0.025.')
assert p['source']['main']=='001005a306affdb7a8cb5e812d93733856e4b15e'
assert p['diagnostics']=={'inputs.json': '9ae7565d7210a8e0931b19725fc9c5cd868388cbd4ce0bf5d633ca898fa172c5', 'decision.json': '4b03b4931340cb3a953433e7c224aa95b597198fedb939bd78976bf6c968f8a3', 'cold-base-12.json': '7fc29d3c75460e961a6685a43c3253c48cfbfef871d134401a621b2711872888', 'report-d4.json': 'c8cb6835175fc5e1d8336006720fde31870912c8fd407d07526885f87bcd04ef', 'cold-d4-12.json': '2c24893e83cead3e713ad6541cf382aca9b65e80ebceadec02b197876589bf8f', 'compare-d4.json': 'b697beff13b636572654663dfd9ab692c22e92ced8742808e634c4a53658f60d', 'report-d5.json': '3134112d18386712c236eb5c4364c546013b10b65f46ce63ffe5b730fae4d53c', 'cold-d5-12.json': 'f36c68efc438dcdd454ddb05638269771ff88f3eb7fa188b419ce5cbacb2b31e', 'compare-d5.json': 'b697beff13b636572654663dfd9ab692c22e92ced8742808e634c4a53658f60d', 'report-d6.json': 'dd9f63d011b91dd18df02dfad1f1c26ccf67bdb2481535693884f3abad7438f1', 'cold-d6-12.json': 'afccda51399f212500412c76da107ebfadf40a1679446586340e0f01ab208c32', 'compare-d6.json': 'b697beff13b636572654663dfd9ab692c22e92ced8742808e634c4a53658f60d'}
assert all(sha(fit/k)==v for k,v in p['diagnostics'].items())
assert p['weights']==dict.fromkeys(['control','trial'],'b79b436f52db150db3ebed71172d80c88e9c16dee2babf6f78708534df212bd2')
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
assert sha(R/'qualification.json')==sha(D/'net4-product-policy-cost'/'decision.json')
prev=D/'net4-product-policy-reserve'
assert sha(prev/'previous.json')=='900e52ec1d945ad4bec626b20d520c620ce8b637c0a3d1bb1b6b45e15df8b3ce'
key=lambda row:' '.join(row['fen'].split()[:4])
exclude=set(read(prev/'previous.json')['excluded'])
panel=read(R/'opening-audit.json')
assert len(exclude)==9039 and set(panel['excluded'])==exclude
assert not exclude.intersection(key(row) for row in panel['audit'])
assert len({key(g) for lane in p['schedule'].values() for g in lane})==180
print('Prior board exclusions and unchanged engine inputs verified')

"""Reuse identical cost clone and change only address generation for the extra outputs."""
from pathlib import Path
import hashlib,json,shutil
R=Path(__file__).resolve().parent
C=R.parent/'net4-product1024-group-cost'
V=R.parent/'net4-product1024-group-vector'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
assert __debug__
assert sha(C/'sha256.json')=='82397f110fafc22760c14ea9ac4c06ac6e5fb6c5dc04e4352da4fd09e497fdd3'
assert sha(V/'lane.py')=='2ed633ecb4aa65229174cc4359c034c240781595e322456f52d1c4987555b749'
prev=json.loads((C/'inputs.json').read_bytes())
mf=json.loads((C/'sha256.json').read_bytes())
assert sha(C/'inputs.json')==mf['inputs.json']
assert not (R/'inputs.json').exists()
for name in ('base','product'):(R/name).mkdir()
for f,digest in prev['hashes'].items():
    assert sha(C/f)==digest==mf[f]
    if f in ('PLAN.md','build.py'):continue
    if f=='product/zeval.py':
        old=(C/f).read_text()
        i=old.index('def grouped_dot')
        j=old.index('@fixed(',i)
        lane=(V/'lane.py').read_text()
        assert lane.strip()==old[i:j].replace('us,them,w,off','us,them,values,off').replace('    total=w[off+2080]',
            '    w=values[off:off+2081]\n    total=w[2080]').replace('w[off+','w[').strip()
        data=old[:i]+lane+old[j:]
        compile(data,f,'exec')
        (R/f).open('x',encoding='utf8',newline='\n').write(data)
    else:shutil.copyfile(C/f,R/f)
out={f:sha(R/f) for f in prev['hashes']}
assert {f for f in out if out[f]!=prev['hashes'][f]}=={'PLAN.md','build.py','product/zeval.py'}
(R/'inputs.json').open('x',encoding='utf8',newline='\n').write(json.dumps(dict(hashes=out,otherBytes=prev['otherBytes'],
   source={C.name+'/sha256.json':sha(C/'sha256.json'),V.name+'/lane.py':sha(V/'lane.py')}),indent=1,sort_keys=True))
print(sha(R/'inputs.json'),flush=True)

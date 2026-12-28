"""Swap only the trained weights in a pinned, already tested competition build."""
import hashlib,json,sys
from pathlib import Path

R=Path(__file__).resolve().parent
D=R.parent
S=D/'net4-product-ordinal-fit'
W=S/'fast/run-4'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_bytes())
def save(n,b):
    if not isinstance(b,str):b=json.dumps(b,indent=2,sort_keys=True)+'\n'
    if n.endswith('.py'):compile(b,n,'exec')
    if (R/n).exists():assert (R/n).read_bytes()==b.encode()
    else:
        with (R/n).open('xb') as f:f.write(b.encode())

def install():
    template=D/'net4-product-t80-check/package_check.py'
    assert sha(template)=='acf81ee4ddf979eba83a264637e1b61a4cf70ec526184781995f6bc5b6e822c2'
    src=read(S/'sources.json')
    assert src['variant']=='ordinal'
    p=D/'sage-main-product'
    pins=read(p/'provenance.json')['file_sha256']
    assert len(pins)==77 and all(sha(p/n)==h for n,h in pins.items())
    assert pins['weights.npz']==src['model']
    save('control.json',pins)
    s=template.read_text()
    s=s.replace('net4-product-t80-fit',S.name)
    s=s.replace('e8d212e953326a576e9d6b38d49736565d32eb048af146b9e4c23a220dc4cca2',sha(S/'fast/ready.json'))
    s=s.replace("['mixed']","['ordinal']")
    save('package_check.py',s)

def audit():
    src=read(S/'sources.json')
    record=read(W/'verified.json')
    base=D/src['source']/'fast/run-4/verified.json'
    assert sha(base)==src['verified']
    old=read(base)
    im=old['scores'][src['old_score_tag']]
    assert im['per_row']==record['scores']['incumbent']['per_row']
    c=read(R/'cold-12.json')
    assert c['script']==sha(R/'package_check.py') and c['trained']==sha(S/'fast/ready.json')
    assert c['files']['weights.npz']==record['scores']['ordinal']['sha256']
    pins=read(R/'control.json')
    assert set(pins)==set(c['files']) and [k for k in pins if pins[k]!=c['files'][k]]==['weights.npz']
    assert c['environment']['python']=='3.12.10' and len(c['results'])==10 and all(c['gates'].values())
    a=record['history'][-1]/old['history'][-1]
    b=record['scores']['ordinal']['mae']/im['mae']
    assert 0<a<float('inf') and 0<b<float('inf')
    result=dict(validation_ratio=a,error_ratio=b,play=True,
        package=sha(R/'cold-12.json'),prior=sha(base),trained=sha(W/'verified.json'),control=sha(R/'control.json'))
    save('audit.json',result)
    print(result)

if __name__=='__main__':
    assert __debug__ and sys.version_info[:3]==(3,12,10)
    {'install':install,'audit':audit}[sys.argv[1]]()

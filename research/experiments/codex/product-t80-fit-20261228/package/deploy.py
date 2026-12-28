"""Swap only the trained weights in a pinned, already tested competition build."""
import hashlib,json,sys
from pathlib import Path

R=Path(__file__).resolve().parent
D=R.parent
S=D/'net4-product-t80-fit'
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
    template=D/'net4-product-walsh-check/package_check.py'
    assert sha(template)=='8738b02201f21846b7508c833a6419adc185aac323b188978e56cd48c91d4a21'
    src=read(S/'sources.json')
    walsh=src['variant']=='walsh'
    if walsh:
        p=D/'net4-product-walsh-check/stage/12'
        pins=read(p.parents[1]/'cold-12.json')['files']
    else:
        assert src['variant']=='t13'
        p=D/'sage-main-product'
        pins=read(p/'provenance.json')['file_sha256']
    assert len(pins)==77+2*walsh and all(sha(p/n)==h for n,h in pins.items())
    assert pins['weights.npz']==src['model']
    save('control.json',pins)
    s=template.read_text()
    s=s.replace('net4-product-walsh-fit','net4-product-t80-fit')
    s=s.replace('517058c6bc735138c9248c902515c29866f4e96445214e862d8bfa8e748fa85d',sha(S/'fast/ready.json'))
    s=s[:s.index('    pins=read(')]+f"""    assert read(S/'fast/ready.json')['parent']==sha(S/'ready.json')
    prior=D/{p.relative_to(D).as_posix()!r}
    assert sha(R/'control.json')=='{sha(R/'control.json')}'
    pins=read(R/'control.json')
    assert pins['weights.npz']==read(S/'sources.json')['model']
    assert record['scores']['mixed']['sha256']==sha(model)
    assert record['scores']['mixed']['exact']==837
    pins['weights.npz']=sha(model)
    assert len(pins)=={len(pins)} and sum(k.startswith('syzygy/') for k in pins)==70
"""+s[s.index('    version=sys.version_info.minor'):]
    s=s[:s.index('        src=(MAIN/')]+"""        src=model if name=='weights.npz' else prior/name
"""+s[s.index('        dst=stage/name'):]
    if not walsh:
        s=s.replace('zpaired,zdense,','').replace(' and zpaired.AVX2','')
        s=s[:s.index('    assert zdense.STRIDE')]+"""    assert e.w2.shape==(8200,) and e.w2.dtype==numpy.float64
"""+s[s.index('    assert e.mode==1'):]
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
    assert c['files']['weights.npz']==record['scores']['mixed']['sha256']
    pins=read(R/'control.json')
    assert set(pins)==set(c['files']) and [k for k in pins if pins[k]!=c['files'][k]]==['weights.npz']
    assert c['environment']['python']=='3.12.10' and len(c['results'])==10 and all(c['gates'].values())
    a=record['history'][-1]/old['history'][-1]
    b=record['scores']['mixed']['mae']/im['mae']
    result=dict(validation_ratio=a,error_ratio=b,play=not(a>1.1 and b>1.1),
        package=sha(R/'cold-12.json'),prior=sha(base),trained=sha(W/'verified.json'),control=sha(R/'control.json'))
    save('audit.json',result)
    print(result)

if __name__=='__main__':
    assert __debug__ and sys.version_info[:3]==(3,12,10)
    {'install':install,'audit':audit}[sys.argv[1]]()

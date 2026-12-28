"""Build the competition-clock test player from the signed readout and actual fourth export."""
from pathlib import Path
import hashlib,sys,json
R=Path(__file__).resolve().parent
D=R.parent
S=D/'net4-product-walsh-fit'

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_bytes())

def change(s,a,b):
    assert s.count(a)==1,a
    return s.replace(a,b)

def create():
    template=D/'net4-product-dense-choices/package_check.py'
    assert sha(template)=='a3eaebfafcb46e4b2ccf87701a430ee2426061f2f7038f50eed8c5e9f0a6508a'
    s=template.read_bytes().decode()
    s=change(s,'net4-product-dense-fit','net4-product-walsh-fit')
    s=change(s,'3b4a5dae4cfdf8487b9bd8018c29c002cc9ff492b51410a8a4c90817a5270f37',
             '517058c6bc735138c9248c902515c29866f4e96445214e862d8bfa8e748fa85d')
    s=change(s,"    pins['weights.npz']=sha(model)","""    pins['weights.npz']=sha(model)
    assert read(S/'fast/ready.json')['parent']==sha(S/'ready.json')
    pins['zdense.py']=read(S/'ready.json')['files']['zdense.py']
    assert pins['zdense.py']==read(S/'kernel.json')['kernel']
    assert record['scores']['walsh32']['sha256']==sha(model)
    assert record['scores']['walsh32']['exact']==837""")
    s=change(s,"else C/'dense'/name","else S/name if name=='zdense.py' else C/'dense'/name")
    s=change(s,"    e=agent.ENGINE","""    e=agent.ENGINE
    assert zdense.STRIDE==5232 and e.w2.shape==(41856,)
    assert e.w2.dtype==numpy.int16""")
    compile(s,'package_check.py','exec')
    with (R/'package_check.py').open('xb') as f:f.write(s.encode())
def audit():
    prior=read(D/'net4-product-dense-fit/fast/run-4/verified.json')
    trained=read(S/'fast/run-4/verified.json')
    assert trained['scores']['dense8']['per_row']==prior['scores']['dense8']['per_row']
    cold=read(R/'cold-12.json')
    assert cold['script']==sha(R/'package_check.py')
    assert cold['trained']==sha(S/'fast/ready.json')
    assert cold['files']['weights.npz']==trained['scores']['walsh32']['sha256']
    assert len(cold['results'])==10 and cold['environment']['python']=='3.12.10'
    assert all(cold['gates'].values())
    validation=trained['history'][-1]/prior['history'][-1]
    error=trained['scores']['walsh32']['mae']/prior['scores']['dense8']['mae']
    result=dict(validation_ratio=validation,error_ratio=error,
                play=not (validation>1.1 and error>1.1),
                prior=sha(D/'net4-product-dense-fit/fast/run-4/verified.json'),
                trained=sha(S/'fast/run-4/verified.json'),package=sha(R/'cold-12.json'))
    with (R/'audit.json').open('xb') as f:f.write((json.dumps(result,sort_keys=True,indent=1)+'\n').encode())
    print(result)
if __name__=='__main__':
    assert __debug__
    {'install':create,'audit':audit}[sys.argv[1]]()

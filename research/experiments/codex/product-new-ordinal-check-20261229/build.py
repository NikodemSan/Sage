"""Verify that the fixed ordinal export is suitable for the current Packed player."""
from pathlib import Path
import hashlib,json,subprocess,sys,re
R=Path(__file__).resolve().parent
D=R.parent
LIVE=D/'net4-product-quiet-live'
MAIN=D/'sage-ryzen-mainout'
PRICES=D/'net4-product-policy-cost'
FIT=D/'net4-product-ordinal-fit'/'fast'/'run-4'
HISTORIES='bad688903d9b16e97f6a2601c6accb13d03cf2454b3fa2c80f04783bcdee31dc'
T='b79b436f52db150db3ebed71172d80c88e9c16dee2babf6f78708534df212bd2'
W='513a9b172dd1f2e5713b5a1e8593eee1cecbd366be0377b81ebac46dad1b0842'
ARMS=('trial',)
CODE='build.py cold.py play.py oracle.py resource_lane.py PLAN.md'.split()

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_bytes())
def put(p,b):
    if p.exists():
        assert p.is_file() and not p.is_symlink() and p.read_bytes()==b,p.name
    else:
        p.parent.mkdir(parents=True,exist_ok=True)
        with p.open('xb') as f:f.write(b)
def persist(p,d):put(p,(json.dumps(d,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode())
def player(name):return R/'staging'/('cold-'+name+'-12')
def export():
    paths=[p for p in sorted(FIT.glob('*.npz')) if sha(p)==W]
    assert paths
    return paths[0]
def verify(arms=()):
    assert __debug__ and sys.version_info[:3]==(3,12,10)
    rec=read(R/'inputs.json')
    assert rec['scripts']=={n:sha(R/n) for n in CODE}
    assert rec['cases']==sha(LIVE/'cases.json')==HISTORIES
    assert rec['main']==sha(MAIN/'provenance.json') and rec['engines']['trial']['weights.npz']==W
    for a in arms:
        assert a in ARMS and all(sha(player(a)/n)==h for n,h in rec['engines'][a].items())
    return sha(R/'inputs.json')
def materialize(name):
    assert name=='trial'
    files=read(R/'inputs.json')['engines'][name]
    dst=player(name)
    assert not dst.exists()
    size=0
    weight=export()
    for n,h in files.items():
        f=weight if n=='weights.npz' else MAIN/n
        assert f.resolve().is_relative_to(D.resolve()) and (dst/n).resolve().is_relative_to(dst.resolve())
        assert sha(f)==h
        put(dst/n,f.read_bytes())
        assert sha(dst/n)==h
        size+=f.stat().st_size
    assert size<50_000_000
    assert not any(p.suffix in ('.pyc','.nbc','.nbi') for p in dst.rglob('*'))
    return size,files

def check(pin):
    assert __debug__ and re.fullmatch('[0-9a-f]{40}',pin) and sys.version_info[:3]==(3,12,10)
    baseline=read(MAIN/'provenance.json')['file_sha256']
    assert baseline['weights.npz']==T and 'zpaired.py' in baseline
    assert all(sha(MAIN/n)==h for n,h in baseline.items())
    assert sha(PRICES/'inputs.json')=='9ae7565d7210a8e0931b19725fc9c5cd868388cbd4ce0bf5d633ca898fa172c5'
    choice='d6' if 'policy.npz' in baseline else 'base'
    assert (pin=='001005a306affdb7a8cb5e812d93733856e4b15e')==(choice=='base')
    assert read(PRICES/'inputs.json')['engines'][choice]==baseline
    old=PRICES/('cold-'+choice+'-12.json')
    assert read(old)['files']==baseline and read(old)['under_30_s']
    new=dict(baseline)
    new['weights.npz']=W
    assert [k for k,v in new.items() if v!=baseline[k]]==['weights.npz']
    weight=export()
    assert sha(weight)==W
    import numpy as np
    with np.load(weight,allow_pickle=False) as ar:
        rows=ar['w1']
        proj=ar['w2']
        assert rows.shape==(6145,1024) and proj.shape==(8200,) and rows.dtype==proj.dtype==np.int16
        rows=rows.astype(np.int64)
        heads=proj.astype(np.int64).reshape(8,1025)
    acc=int(34*np.abs(rows[:-1]).max()+np.abs(rows[-1]).max())
    lane=int(np.abs(heads[:,:1024]).reshape(8,2,-1,2,8,2).sum(axis=(2,5)).max())*32768
    total=int(np.abs(heads).sum(axis=1).max())*65025
    assert acc<2**15 and lane<2**31 and total*400<2**63
    body=dict(pin=pin,main=sha(MAIN/'provenance.json'),reference=sha(old),policy=choice=='d6',arm='trial',
              engines=dict(base=baseline,trial=new),cases=HISTORIES,file=weight.name,
              bounds=dict(accumulator=acc,lane=lane,total=total),scripts={n:sha(R/n) for n in CODE})
    persist(R/'inputs.json',body)
    lock=verify()
    for script in ['cold','oracle']:
        out=R/(script+'-trial-12.json')
        if not out.exists():subprocess.run([sys.executable,'-B','-u',script+'.py','trial'],check=True,cwd=R)
    c=read(R/'cold-trial-12.json')
    a=read(R/'oracle-trial-12.json')
    assert lock==verify(['trial'])==a['lock']==c['input']
    assert c['files']==new and c['environment']==read(old)['environment']==a['versions']
    assert a['data']['roots']==340 and a['data']['count']['positions']>1000
    assert max(c['memory'].values())<2_000_000_000 and c['runtime_bytes']<50_000_000
    decision=dict(eligible=c['under_30_s'],lock=lock,control=choice,trial='trial',pin=pin,
                  proofs={n:sha(R/n) for n in ['cold-trial-12.json','oracle-trial-12.json']})
    persist(R/'decision.json',decision)
    print(body['bounds'],decision,flush=True)
if __name__=='__main__':check(*sys.argv[1:])

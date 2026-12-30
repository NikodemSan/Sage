"""Verify that the fourth pawn-coverage export is suitable for the current Packed player."""
from pathlib import Path
import hashlib,json,subprocess,sys,re
R=Path(__file__).resolve().parent
D=R.parent
LIVE=D/'net4-product-quiet-live'
MAIN=D/'sage-ryzen-mainout'
COST=D/'net4-product-pawn-cost'
ARM='joined'
REVIEW='08767b6cba4b50d933f83d5cd6ca51a567707be8824dae8ccacb26a8276e8eae'
FIT_AUDIT='55cee6baafcfc3a016659706d9d9fc080f2c48cde7eb80d2346e9261066d62bc'
FIT=D/'net4-product-pawn-fit'/'fast'/'run-4'
HISTORIES='bad688903d9b16e97f6a2601c6accb13d03cf2454b3fa2c80f04783bcdee31dc'
T='b79b436f52db150db3ebed71172d80c88e9c16dee2babf6f78708534df212bd2'
W='3dd599836f939410a226616c0609137882a0cec6f7ed7538c8bcc9a03e971c2a'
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
    f=FIT/'epoch-4.npz'
    assert sha(FIT/'verified.json')==FIT_AUDIT
    result=read(FIT/'verified.json')
    assert result['exports'][f.name]==sha(f)==W and result['optimizer_steps']==198144
    assert result['parity']['exact']==837
    return f
def verify(arms=()):
    assert __debug__ and sys.version_info[:3]==(3,12,10)
    rec=read(R/'inputs.json')
    assert sha(COST/'report.json')==REVIEW and sha(COST/'inputs.json')==read(COST/'report.json')['lock']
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
        f=weight if n=='weights.npz' else COST/'staging'/('cold-'+ARM+'-12')/n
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
    assert pin=='001005a306affdb7a8cb5e812d93733856e4b15e' and sha(MAIN/'provenance.json')=='b26634b6496a7f2b9159ed74d3bd0eea62cc13ae9cca71766cd75b2d4e553c71'
    assert sha(COST/'report.json')==REVIEW and read(COST/'report.json')['chosen']==ARM
    assert sha(COST/'inputs.json')==read(COST/'report.json')['lock']
    prior=read(COST/'inputs.json')['engines']
    old=COST/('cold-'+ARM+'-12.json')
    assert read(old)['under_30_s'] and read(old)['files']==prior[ARM]
    assert len(baseline)==len(prior[ARM])==78 and set(baseline)==set(prior[ARM])
    assert all(prior['base'][n]==v for n,v in baseline.items() if n!='weights.npz')
    new=dict(prior[ARM])
    new['weights.npz']=W
    changed=sorted(n for n,v in new.items() if v!=baseline[n])
    expected=['weights.npz','zengine.py','zeval.py','zpaired.py']
    if ARM!='contact':expected.append('zsearch.py')
    if ARM in ('both','joined'):expected.append('zboard.py')
    assert changed==sorted(expected)
    weight=export()
    assert sha(weight)==W
    import numpy as np
    with np.load(weight,allow_pickle=False) as ar:
        rows=ar['w1']
        proj=ar['w2']
        assert rows.shape==(18433,1024) and proj.shape==(8200,) and rows.dtype==proj.dtype==np.int16
        rows=rows.astype(np.int64)
        heads=proj.astype(np.int64).reshape(8,1025)
    acc=int(34*np.abs(rows[:-1]).max()+np.abs(rows[-1]).max())
    lane=int(np.abs(heads[:,:1024]).reshape(8,2,-1,2,8,2).sum(axis=(2,5)).max())*32768
    total=int(np.abs(heads).sum(axis=1).max())*65025
    assert acc<2**15 and lane<2**31 and total*400<2**63
    body=dict(pin=pin,main=sha(MAIN/'provenance.json'),reference=sha(old),policy=False,selection=ARM,changed=changed,price=REVIEW,fit=FIT_AUDIT,arm='trial',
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
    assert a['data']['roots']==344 and a['data']['count']['positions']==11829
    assert max(c['memory'].values())<2_000_000_000 and c['runtime_bytes']<50_000_000
    decision=dict(eligible=c['under_30_s'],lock=lock,control='base',trial='trial',pin=pin,
                  proofs={n:sha(R/n) for n in ['cold-trial-12.json','oracle-trial-12.json']})
    persist(R/'decision.json',decision)
    print(body['bounds'],decision,flush=True)
if __name__=='__main__':check(*sys.argv[1:])

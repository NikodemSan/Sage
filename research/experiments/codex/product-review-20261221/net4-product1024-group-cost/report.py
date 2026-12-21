from pathlib import Path
import json,hashlib
import numpy as np
R=Path(__file__).resolve().parent
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
plan=json.loads((R/'plan.json').read_bytes())
for obj in [plan,json.loads((R/'inputs.json').read_bytes())]:
    for f,h in obj['hashes'].items():assert sha(R/f)==h
rows=[json.loads(l) for l in (R/'timed.jsonl').read_text().splitlines()]
ref=rows[0]
searches=[None]*48
used=set()
for x in rows[6:]:
    req=x['req'];i=req['i']
    if req['arm']=='base' and req['rep']==0:searches[i]=x
    used.add((req['arm'],i,req['rep']))
assert len(used)==576
assert {r['meta']['arm'] for r in rows[:6]}=={'base','product'}
for r in rows[:6]:assert r['meta']['sha']==sha(R/r['meta']['arm']/'weights.npz')
for a in ('base','product'):
    for i in range(48):
        cs=[r['req']['cpu'] for r in rows[6:] if r['arm']==a and r['req']['i']==i]
        assert sorted(cs)==[4*(i%3)]*3+[4*(i%3)+2]*3
assert len(rows)==582
for r in rows[:6]:
    assert r['checks']==ref['checks'] and r['digest']==ref['digest'] and r['warm']['result']==searches[0]['result']
assert [a['req'] for a in rows[6:]]==plan['schedule']
ns=np.zeros((2,48,6),np.int64)
for row in rows[6:]:
    d=row['req']
    i,p=d['i'],d['rep']
    assert row['result']==searches[i]['result'] and row['arm']==d['arm']
    ns[int(d['arm']=='product'),i,p]=row['ns']
assert np.all(ns>0)
n=sum(r['result']['nodes'] for r in searches)*6
a,b=ns.sum(axis=2)
rng=np.random.default_rng(171230)
w=rng.multinomial(48,np.ones(48)/48,size=20000)
report=dict(parity=ref['checks'],warmImport=[r['meta']['load_s'] for r in rows[:6]],nodes=n,base=n*1e9/a.sum(),fast=n*1e9/b.sum(),
            speedPercent=100*(a.sum()/b.sum()-1),ci=np.percentile(100*((w@a)/(w@b)-1),[2.5,97.5]).tolist(),
            byPass=(100*(ns[0].sum(0)/ns[1].sum(0)-1)).tolist(),win=int((a>b).sum()))
report['oracle']=json.loads((R/'oracle.json').read_bytes())
assert report['oracle']['queries']==23859+2*841
report['product']=report.pop('fast')
assert report['oracle']['changed']>=10000
report['packageBytes']=sum(p.stat().st_size for p in (R/'product').glob('*') if p.is_file())+obj['otherBytes']
report['control']='trained Product 1024 T13'
report['trial']='equivalent nonlinear grouped Product 1024'
report['totalSByArm']=[a.sum()/1e9,b.sum()/1e9]
report['meetsCostGate']=bool(report['speedPercent']>=-7.5 and max(report['warmImport'])<=30 and report['packageBytes']<50000000)
print(report)
(R/'summary.json').write_text(json.dumps(report,indent=1))
(R/'sha256.json').write_text(json.dumps({p.relative_to(R).as_posix():sha(p) for p in R.rglob('*') if p.suffix in ('.py','.inc','.json','.jsonl','.md','.npz') and p.name!='sha256.json'},indent=2))

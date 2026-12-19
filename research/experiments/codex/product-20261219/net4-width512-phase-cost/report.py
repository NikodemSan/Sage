from pathlib import Path
import json,hashlib,numpy as np,chess
R=Path(__file__).resolve().parent
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def lines(p):return [json.loads(l) for l in (R/p).read_text().splitlines()]
def read(p):return json.loads((R/p).read_bytes())
for p in ['plan.json','inputs.json']:
    for f,h in read(p)['hashes'].items():assert sha(R/f)==h,f
rows=lines('timed.jsonl')
ref,*old=lines('counter8-verified.jsonl')
assert len(rows)==870
for row in rows[:6]:
    assert row['warm']['result']==old[0]['result'] and row['digest']==ref['digest'] and row['checks']==ref['checks']
    assert row['meta']['sha']==sha(R/row['meta']['arm']/'weights.npz')
assert [r['req'] for r in rows[6:]]==read('plan.json')['schedule']
ns=np.zeros((2,72,6),np.int64)
cpus=np.zeros_like(ns)
roots=read('roots.json')
expected={i:r['result'] for i,r in enumerate(old)}
for row in rows[6:]:
    d=row['req']
    i,p=d['i'],d['rep']
    assert row['result']==expected.setdefault(i,row['result']) and row['arm']==d['arm']
    assert row['result']['fen']==roots[i]['fen']
    arm=int(d['arm']=='phase')
    ns[arm,i,p]=row['ns']
    cpus[arm,i,p]=d['cpu']
assert np.all(ns>0)
assert np.array_equal(np.sort(cpus[0]),np.sort(cpus[1]))
def group(lo,hi):
    a,b=ns[:,lo:hi].sum(axis=2)
    n=6*sum(expected[i]['nodes'] for i in range(lo,hi))
    w=np.random.default_rng(171231).multinomial(hi-lo,np.ones(hi-lo)/(hi-lo),size=20000)
    return dict(nodes=n,base=n*1e9/a.sum(),phase=n*1e9/b.sum(),delta=100*(a.sum()/b.sum()-1),
        ci=np.percentile(100*((w@a)/(w@b)-1),[2.5,97.5]).tolist(),
        passes=(100*(ns[0,lo:hi].sum(0)/ns[1,lo:hi].sum(0)-1)).tolist(),win=int((a>b).sum()))
splits={}
for v in read('../net4-scale812/data/manifest.json')['train']:
    for i,n in enumerate(v['piece_counts']):
        key='high' if i>=14 else 'low'
        splits[key]=splits.get(key,0)+n
assert sum(splits.values())==811597824
count=0
for r in read('test.json'):
    b=chess.Board(r['fen'])
    if len(b.piece_map())==14:count+=sum(b.is_capture(m) for m in b.legal_moves)
report=dict(splits=splits,boundary=count,load=[r['meta']['load_s'] for r in rows[:6]],parity=ref['checks'],
    primary=group(0,48),stress=group(48,72),at14=group(48,60),at15=group(60,66),at12=group(66,72))
print(report)
(R/'summary.json').write_text(json.dumps(report,indent=2))
(R/'sha256.json').write_text(json.dumps({p.relative_to(R).as_posix():sha(p) for p in R.rglob('*') if p.suffix in ('.py','.json','.jsonl','.md','.npz') and p.name!='sha256.json'},indent=2))


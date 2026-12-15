"""Summarise the frozen 837 game-position comparisons, paired by archive source, worker and opening pair."""
import sys,hashlib,json,math,time
from pathlib import Path
H=Path(__file__).resolve().parent
R=H.parent
sys.path.insert(0,str(R))
import numpy as np,chess
def read(p):return json.loads(p.read_bytes())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
plan=read(H/'plan.json')
game=read(R/'test.json')
assert sha(R/'test.json')==plan['test']
keys=[(r['source'],r['cpu'],r['game']) for r in game]
u=sorted(set(keys))
ix=np.array([u.index(k) for k in keys])
sizes=np.bincount(ix)
rng=np.random.default_rng(151226)
samples=rng.integers(len(u),size=(10000,len(u)))
def ci(x):
    data=np.asarray(x,dtype=float)
    assert len(data)==len(game)
    bygroup=np.bincount(ix,weights=data)
    boot=bygroup[samples].sum(axis=1)/sizes[samples].sum(axis=1)
    return dict(mean=float(data.mean()),interval=np.quantile(boot,[.025,.975]).tolist(),clusters=len(u))
def search():
    scores=[]
    for n,cpu in enumerate(plan['cpus']):
        a=read(H/f'lane-{n}.json')
        assert a['cpu']==cpu and a['weights']==sha(R/'export/weights.npz') and a['script']==sha(H/'screen.py') and a['plan']==sha(H/'plan.json')
        scores+=a['records']
    scores.sort(key=lambda a:a['index'])
    assert [r['index'] for r in scores]==list(range(len(game)))
    def get(r):
        if r['pin']['move']==r['new']['move']:return 0
        return max(-500,min(500,r['new']['judge']))-max(-500,min(500,r['pin']['judge']))
    diff=np.array([get(r) for r in scores])
    summary=dict(n=len(scores),changed=sum(r['pin']['move']!=r['new']['move'] for r in scores),
        bounded=sum(any(r[a].get('bound') for a in ['pin','new']) for r in scores),
        cp_delta=ci(diff),better20=int((diff>20).sum()),worse20=int((diff< -20).sum()),
        better100=int((diff>100).sum()),worse100=int((diff< -100).sum()))
    hits=[]
    for a in ['pin','new']:
        hit=np.array([int(r[a]['move']==g['move']) for r,g in zip(scores,game)])
        hits.append(hit)
        nodes=sum(r[a]['nodes'] for r in scores)
        seconds=sum(r[a]['ns'] for r in scores)/1e9
        summary[a]=dict(nodes=nodes,seconds=seconds,nps=nodes/seconds,sf_match=int(hit.sum()),early=sum(r[a]['depth']<12 for r in scores))
    summary['sf_agreement_delta']=ci(hits[1]-hits[0])
    summary['delta_by_source']={source:float(np.mean([d for d,r in zip(diff,game) if r['source']==source])) for source in sorted(set(k[0] for k in keys))}
    archived=R.parent/'net4-data-rebuild/assessment'
    previous=sorted([r for i in range(6) for r in read(archived/f'lane-{i}.json')['records']],key=lambda r:r['index'])
    assert len(previous)==len(scores)
    summary['repeated_control']={k:sum(r['pin'][k]==old['new'][k] for r,old in zip(scores,previous)) for k in ('cp','depth','move','nodes')}
    summary['throughput_ratio']=summary['new']['nps']/summary['pin']['nps']
    summary['elapsed_ratio']=summary['new']['seconds']/summary['pin']['seconds']
    print(json.dumps(summary,indent=2))
    (H/'search.json').write_text(json.dumps(summary,indent=2))
if __name__=='__main__':
    search()

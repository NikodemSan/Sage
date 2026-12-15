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
def static():
    import parity
    from nnue_common import np_eval
    import zboard as zb
    s=read(R/'fast/run/status.json')
    assert s['state']=='complete'
    pcs=np.full((len(game),32),768,dtype='int64')
    kings=[];stm=[];half=[];mat=[];counts=[]
    for i,r in enumerate(game):
        b=chess.Board(r['fen'])
        p=[(v.piece_type-1+6*int(not v.color))*64+k for k,v in b.piece_map().items()]
        pcs[i,:len(p)]=p
        counts.append(len(p))
        kings.append([b.king(True),b.king(False)])
        stm.append(int(not b.turn))
        half.append(b.halfmove_clock)
        mat.append(208+sum(int(zb.PIECE_VAL[q//64+1]) for q in p if q//64%6!=5)//120)
    target=np.array([r['cp'] for r in game])
    sigmoid=lambda x:1/(1+np.exp(-x/400))
    scores=[]
    arrays={}
    for j in range(5):
        p=R/'weights.npz' if not j else R/f'fast/run/epoch-{j}.npz'
        parity_check=parity.measure(p)
        z=dict(np.load(p,allow_pickle=False))
        if j:
            meta=json.loads(str(z['metadata']))['training']
            assert meta['steps']==j*12384 and meta['loss']==s['history'][j-1] and meta['recipe']==s['lock']
            assert f'export {p.name} {sha(p)}' in (R/'fast/run/training.log').read_text()
        y=np_eval(z,pcs,np.array(stm),np.array(kings))*np.array(mat)//256
        y=np.clip(y-y*np.array(half)//212,-20000,20000)
        arrays[p.name]=y.tolist()
        mae=abs(y-target)
        sq=(sigmoid(y)-sigmoid(target))**2
        assert parity_check['exact']==len(game) and abs(parity_check['mae']-mae.mean())<1e-10
        if not j:base=mae.copy();base2=sq.copy()
        by_material={}
        for lo,hi in [(7,12),(13,20),(21,32)]:
            mask=(np.array(counts)>=lo)&(np.array(counts)<=hi)
            by_material[f'{lo}-{hi}']=dict(n=int(mask.sum()),mae=float(mae[mask].mean()))
        rec=dict(name=p.name,**parity_check,archive_loss=s['history'][j-1] if j else read(R/'check.json')['pin_val_loss'],
            delta_abs=ci(mae-base),delta_sigmoid_mse=ci(sq-base2),by_material=by_material,
            abs_score=float(np.abs(y).mean()),corr=float(np.corrcoef(y,target)[0,1]))
        scores.append(rec)
        print(p.name,rec['archive_loss'],rec['mae'],rec['mse'],rec['delta_abs'],flush=True)
    assert scores[-1]['sha256']==s['engine_check']['sha256']
    (H/'static.json').write_text(json.dumps(dict(scores=scores,per_row=arrays),indent=1))
def search():
    scores=[]
    for n,cpu in enumerate(plan['cpus']):
        a=read(H/f'lane-{n}.json')
        assert a['cpu']==cpu and a['weights']==sha(R/'fast/run/epoch-4.npz') and a['script']==sha(H/'screen.py') and a['plan']==sha(H/'plan.json')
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
    print(json.dumps(summary,indent=2))
    (H/'search.json').write_text(json.dumps(summary,indent=2))
if __name__=='__main__':
    {'static':static,'search':search}[sys.argv[1]]()

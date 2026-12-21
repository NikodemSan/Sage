"""Locked sample, all scores. Positive gains mean lower loss."""
from pathlib import Path
import os,sys,json,hashlib,collections
R=Path(__file__).resolve().parent
D=R.parent
T=D/'net4-product-review12'
P=D/'net4-product1024'
sys.path.insert(0,str(T))
from grade_v2 import read,sha,chess,check,BUDGETS,save
assert sha(T/'quality.py')=='0af58bc621d5a6a55bc6cf37facdd5517784325290c82ba74e5bf3d8b5831988'
import quality as m
from quality import np
def sources():
    assert sha(R/'grade_v2.py')=='0394c51db837655dd7ffda7bf23ecef1ca963b3de5b866cf5ecdd16e962b2246'
    assert check()==read(R/'teacher2.json')
    plan=sha(R/'teacher2.json');old=sha(R/'teacher.json')
    assert old=='b4b50d1816b4ff8d85f6c21ead06e1f70b21a54c61a1a5c20f4aba29f570799f'
    assert read(R/'teacher.json')['grader']==sha(R/'grade_pv.py')
    complete=read(R/'complete.json')
    assert complete['plan']==plan and len(complete['raw'])==1536
    probe=read(R/'probe.json')
    out=np.zeros((len(probe),2,3),np.int32)
    bounds=np.zeros_like(out)
    stats=[collections.Counter() for _ in BUDGETS]
    for i,r in enumerate(probe):
        f=R/f'raw/{i:04d}.json'
        assert sha(f)==complete['raw'][f.name]
        z=read(f)
        assert z['id']==i==r['id']
        if z['plan']==old:
            assert i==2 and sha(f)=='d97fbdc6c542a94d5fb87dca158426953916b7f8ddc63bc2930c44c7ec928794'
        else:assert z['plan']==plan
        assert len(z['lines'])==2
        for j,(t,x) in enumerate(zip(r['lines'],z['lines'],strict=True)):
            b=chess.Board(r['fen'])
            for u in t['moves']:b.push_uci(u)
            assert len(b.move_stack)==r['plies'] and b.turn==r['white'] and t['fen']==b.fen(en_passant='fen')
            for k,(v,n) in enumerate(zip(x,BUDGETS,strict=True)):
                assert v['budget']==n and v['nodes']>0 and 0<=v['depth']<=255
                assert type(v['cp'])==int and abs(v['cp'])<=30000
                if v['mate'] is not None:
                    assert v['cp']==chess.engine.Mate(v['mate']).score(mate_score=30000)
                a=b.copy()
                for u in v['pv']:
                    mv=chess.Move.from_uci(u)
                    assert mv in a.legal_moves
                    a.push(mv)
                assert v['pv'] or b.is_game_over()
                if z['plan']==plan:assert type(v['lower'])==type(v['upper'])==bool
                l=int(v.get('lower',False));h=int(v.get('upper',False))
                assert not l*h
                out[i,j,k]=v['cp']
                bounds[i,j,k]=l-h
                stats[k].update({'scores':1,'nodes':v['nodes'],'short':int(v['nodes']<n),
                                 'mate':int(v['mate'] is not None),'pv_moves':len(v['pv']),
                                 'lower':l,'upper':h,'clipped':int(abs(v['cp'])>500)})
    assert len(probe)==1536
    return probe,out,bounds,{str(k):dict(y) for k,y in zip(BUDGETS,stats)}
def packed(probe):
    tests=m.hold(P/'test.json','bc4ee21d3f80346a2cfe179212eb1bd0413b5d24d40b89c063f1bbaa0984e2f9')
    rows=np.array([m.encode(t['fen']) for t in read(tests)]+[m.encode(t['fen']) for r in probe for t in r['lines']],'<i2')
    assert rows.shape==(3909,36)
    return rows
def product(rows):
    v=m.hold(P/'fast/run-4/verified.json','283e5fecc342e3b465b7de7ab5ca7f031bcfb5d19b3670d65acfb6655e06e242')
    a=m.hold(P/'fast/run-4/epoch-4.npz','b79b436f52db150db3ebed71172d80c88e9c16dee2babf6f78708534df212bd2')
    return m.assess('product',v,'product1024',1,a,rows)[837:].reshape(-1,2)
def masks(probe):
    t=np.array([any(z['tactical'] for z in r['lines']) for r in probe])
    w=np.array([r['white'] for r in probe])
    k=np.array([r['plies'] for r in probe])
    assert t.sum()==948 and w.sum()==787
    return dict(all=np.ones(len(k),dtype=bool),tactical=t,quiet=~t,white=w,black=~w,
        plies2=k==2,plies4=k==4,plies6=k==6)
def analyse(probe,reference,candidates,target,extra=None):
    frame=np.array([r['frame'] for r in probe])
    assert (np.bincount(frame)==96).all() and len(np.unique(frame))==16
    draws=np.random.default_rng(20122621).multinomial(16,np.ones(16)/16,size=20000)
    clip=lambda a:np.clip(a.astype(np.int64),-500,500)
    gap=lambda a:a[:,0]-a[:,1]
    target=clip(target)
    g=gap(target).clip(-300,300)
    def metrics(a):
        a=clip(a)
        return dict(mae=abs(a-target).mean(1),cost=.5*(1-np.sign(gap(a))*np.sign(g))*abs(g),
                    bias=(a-target).mean(1),gap_error=abs(gap(a)-g))
    fx=metrics(reference)
    out={}
    groups=masks(probe)
    if extra:groups.update(extra)
    for name,keep in groups.items():
        if not keep.any():continue
        count=np.bincount(frame[keep],minlength=16)
        counts=draws@count
        summary=dict(n=int(keep.sum()),size=count.tolist(),ties=int((g[keep]==0).sum()),
                     reference={k:float(x[keep].mean()) for k,x in fx.items()})
        for title,array in candidates.items():
            y=metrics(array)
            d={k:float(x[keep].mean()) for k,x in y.items()}
            for k in ('mae','cost'):
                gain=(fx[k]-y[k])[keep]
                per_frame=np.bincount(frame[keep],weights=gain,minlength=16)
                results=(draws@per_frame)[counts>0]/counts[counts>0]
                d[k+'_gain']=dict(mean=float(gain.mean()),ci=np.quantile(results,[.025,.975]).tolist(),
                                  positive_frames=int((per_frame>0).sum()))
            summary[title]=d
        out[name]=summary
    return out
def main():
    probe,sf,bounds,stats=sources()
    rows=packed(probe)
    ref=product(rows)
    archive=np.array([[t['cp'] for t in r['lines']] for r in probe],np.int32)
    assert ((archive[:,0]-archive[:,1])>=10).all()
    candidates=dict(archive=archive,shallow=sf[:,:,0])
    res={str(n):analyse(probe,ref,candidates,sf[:,:,k],dict(no_final_bound=~bounds[:,:,k].any(1)))
         for k,n in enumerate(BUDGETS) if k>0}
    full=res['500000'];all5=full['all']['archive'];all1=res['120000']['all']['archive']
    checks=dict(mae=all5['mae_gain']['mean']>=10,mae_low=all5['mae_gain']['ci'][0]>5,
        coverage=full['tactical']['n']>=.25*len(probe),
        preference=all5['cost_gain']['mean']>=3,preference_low=all5['cost_gain']['ci'][0]>0,
        subgroups=all(full[k]['archive']['mae_gain']['mean']>0 for k in
                      ('plies2','plies4','plies6','tactical','white','black')),
        lower_budget=all1['mae_gain']['mean']>0 and all1['cost_gain']['mean']>0,
        versus_shallow=all5['mae']<=full['all']['shallow']['mae']+5)
    a=R/'scores.npz'
    arrays=dict(reference=ref,archive=archive,sf=sf,bounds=bounds,rows=rows)
    if a.exists():
        with np.load(a,allow_pickle=False) as z:
            assert all(np.array_equal(z[k],y) for k,y in arrays.items())
    else:
        with a.open('xb') as w:np.savez_compressed(w,**arrays)
    paths=[R/f for f in ('PLAN.md','complete.json','probe.json','teacher2.json','verified.json','scores.npz',
                           'analyse_pv.py','GRADING-NOTE.md')]+[T/'quality.py']
    for path in paths:m.hold(path)
    save(R/'findings.json',dict(inputs=m.pins,stats=stats,results=res,criteria=checks,eligible=all(checks.values())))
    print(sha(R/'findings.json'),checks,stats)
    for k,b in res.items():
        r=b['all']
        print(k,{q:r[q]['mae'] for q in ['reference','archive','shallow']},r['archive']['mae_gain'],r['archive']['cost_gain'])
if __name__=='__main__':main()

"""Dispatch the original frozen code on the supplemental slots. No match edits."""
from collections import Counter
from pathlib import Path
import json,sys
from freeze import derive,T,S
from original import R,read,sha
import runner
def summary(plan):
    games=[]
    metrics={}
    terms=Counter()
    wdl=Counter()
    manifest={}
    for k in plan['lanes']:
        folder=T/f'cpu{k}'
        rec=read(folder/'verification.json')
        assert rec['cpu']==k
        for file,h in rec['hashes'].items():assert sha(folder/file)==h
        manifest[k]=dict(rec['hashes'],verification=sha(folder/'verification.json'))
        metrics[k]=rec['metrics']
        for g,a in zip(rec['games'],plan['schedule'][str(k)],strict=True):
            assert all(g[f]==v for f,v in a.items()) and g['arm']=='trial'
            wdl[{None:'void',0:'loss',.5:'draw',1:'win'}[g['score']]]+=1
            terms[g['termination']]+=1
            games.append(g)
    assert len(set(g['round'] for g in games))==len(games)==plan['games_planned']
    clean=not any(m.get('fallbacks',0) or m.get('init_failures',0) or m.get('flag',0) for cpu in metrics.values() for m in cpu.values())
    clean &= set(terms)<={'threefold_repetition','checkmate','insufficient_material','stalemate','fifty_moves','max_ply'}
    clean &= not wdl['void']
    return dict(fragment_only=True,usable_as_strength_screen=False,technical_checks_passed=clean,
        games=len(games),plan_sha256=sha(T/'plan.json'),trial_wdl=wdl,terminations=terms,lanes=metrics,hashes=manifest)
if __name__=='__main__':
    assert __debug__
    p=derive()
    assert read(T/'plan.json')==p
    mode=sys.argv[1]
    if mode=='summary':
        assert Path(sys.argv[2]).resolve()==T
        print(json.dumps(summary(p),indent=2))
    else:
        s,t,cpu=Path(sys.argv[2]).resolve(),Path(sys.argv[3]).resolve(),int(sys.argv[4])
        assert s==S and t==T and cpu in p['lanes']
        {'run':runner.run,'verify':runner.verify}[mode](s,t,cpu)

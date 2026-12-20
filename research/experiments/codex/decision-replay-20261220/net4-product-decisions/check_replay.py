"""Prove exact clock reconstruction mechanics on a short recorded prefix. No extensions."""
import copy,os
for k in list(os.environ):
    if k.startswith('SAGE_'):del os.environ[k]
os.environ.update(SAGE_NUMBA_CACHE="0",OMP_NUM_THREADS="1",OPENBLAS_NUM_THREADS="1",MKL_NUM_THREADS="1",NUMBA_NUM_THREADS="1")
from counterfactual import warm,observed,line
from inventory import R,read,sha,store
def check():
    assert __debug__
    games=read(R/'games.json')
    seed=warm()
    results=[]
    for n in (1,25):
        g=games[n-1];assert g['round']==n
        e=copy.deepcopy(seed)
        for d in g['timeline'][:6]:
            if d['arm']!='trial':continue
            v=line(e,d)
            ok=v['observed']==observed(d) and not v['rescue']
            results.append(dict(round=n,ply=d['ply'],expected=observed(d),actual=v['observed'],ok=ok))
            print(results[-1],flush=True)
            assert ok
            e.push_own_move(e.last_move)
    assert len(results)==6 and any(q['actual']['nodes']==0 for q in results)
    store(R/'replay-check.json',dict(results=results,modules=sha(R/'modules.json'),source=sha(R/'counterfactual.py'),
                                   script=sha(R/'check_replay.py')))
if __name__=='__main__':check()

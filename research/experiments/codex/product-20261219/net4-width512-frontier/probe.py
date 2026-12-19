"""Exploratory followup, 1..4 extra plies independently from every child.
Is the error persistent? How often does the actual stand cutoff disagree with
both SF budgets? No engine edits or extensions to normal search. FENs only.
"""
from labels import R,fens
import sys,os,ctypes,json
K=R.parent/'net4-width512-regions11/k8'
assert ctypes.windll.kernel32.SetProcessAffinityMask(ctypes.c_void_p(-1),1<<4)
os.environ.update(SAGE_NUMBA_CACHE='0',NUMBA_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1')
sys.path.insert(0,str(K))
import zengine as eng,zboard as zb
e=eng.Engine(str(K/'weights.npz'))
assert e.sinfo.size==12
with (R/'probe.jsonl').open('x') as out:
    for i,fen in enumerate(fens()[48:]):
        for name in ('tt','mvbuf','scbuf','killers','history','cont','caphist','counter','ss','sbuf','corr','sinfo','tinfo','acc'):
            getattr(e,name).fill(0)
        e.bd,e.st,e.undo,e.hs=zb.new_state()
        e.game_hashes=[]
        e.last_info={};e.last_fen='';e.last_move=0;e.abort=False
        ret=e.search(fen,1000000,1000000,max_depth=4,allow_rescue=False)
        it=[{k:v for k,v in row.items() if k!='ms'} for row in e.last_info['iterations']]
        assert len(it)==4 or e.last_info['forced_move'] or abs(ret[1])>20000
        print(json.dumps(dict(i=i,fen=fen,it=it,ret=ret)),file=out,flush=True)

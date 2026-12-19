"""Confirm normal depth 15 node cost on original 48 games. PV-only treatment.
No timing inference. Compare moves and forecasts at each iteration, including d1-4.
"""
from pathlib import Path
import sys,os,ctypes,json,shutil
R=Path(__file__).resolve().parent
K=R/'pv'
assert ctypes.windll.kernel32.SetProcessAffinityMask(ctypes.c_void_p(-1),1<<6)
os.environ.update(SAGE_NUMBA_CACHE='0',NUMBA_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1')
sys.path.insert(0,str(K))
import zengine as eng,zboard as zb,chess
tr=json.loads((R/'trace.json').read_bytes())
with (R/'full.jsonl').open('x') as out:
    for r in tr:
        e=eng.Engine(str(K/'weights.npz'))
        e.tt.fill(0)
        b=chess.Board()
        for u in r['root']['moves']:
            e.set_position(b.fen())
            b.push_uci(u)
        assert r['root']['fen']==b.fen()
        ret=e.search(b.fen(),1000000,1000000,max_depth=15,allow_rescue=False)
        it=[{k:v for k,v in row.items() if k!='ms'} for row in e.last_info['iterations']]
        assert len(it)==15 and ret[2]==15 and not e.last_info['stats']['stop']
        print(json.dumps(dict(i=r['i'],fen=b.fen(),it=it,ret=ret,nodes=e.last_info['stats']['nodes'])),file=out,flush=True)
        del e

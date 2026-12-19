import os,sys,json,ctypes,time,itertools,hashlib
from pathlib import Path
base=Path(__file__).resolve().parent
arm=sys.argv[1]
assert arm in ('timed','tail','pin')
sys.path.insert(0,str(base/arm))
os.environ.update(SAGE_NUMBA_CACHE='0',NUMBA_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1')
assert ctypes.windll.kernel32.SetProcessAffinityMask(ctypes.c_void_p(-1),64 if arm=='tail' else 4)
start=time.perf_counter()
import numpy as np,chess
import zengine as engine
weights=base/arm/'weights.npz'
sha=hashlib.sha256(weights.read_bytes()).hexdigest()
assert sha=='04384baf00ee8e6cd9b7362168939c95d9a13893fdc8fe68425a2a5cbdd01982'
e=engine.Engine(str(weights))
print('fresh import and load',time.perf_counter()-start,sha)
data=json.loads((base/'../../net4-width512/Stage1/sample.json').read_bytes())['cases']
samples=[]
for i in range(24):
    game=data[i*5]
    pick=game['picks'][i%6]
    b=chess.Board()
    e.game_hashes=[]
    for u in game['history'][:pick['ply']]:
        e.set_position(b.fen())
        b.push_uci(u)
    assert b.fen()==pick['fen']
    samples.append((pick['fen'],list(e.game_hashes)))
packs={0:e.w2}
if arm!='pin':
    for n in (3,7):
        r=np.random.default_rng(143+n)
        z=dict(np.load(weights))
        z.update(j1=r.normal(0,.05,(8,n,1024)),jb1=np.full((8,n),.1),
            j2=r.normal(0,.35,(8,16,n)),jb2=np.full((8,16),.1),j3=np.zeros((8,16)),jb3=np.zeros(8))
        packs[n]=engine.ze.pack(z)
        packs[-n]=engine.ze.pack(z,True)
del e
def run(i,n):
    e=engine.Engine(str(weights))
    e.tt.fill(0)
    e.w2=packs[n]
    fen,hist=samples[i]
    e.game_hashes=hist.copy()
    t=time.perf_counter_ns()
    ret=e.search(fen,1000000,1000000,max_depth=15,allow_rescue=False)
    ns=time.perf_counter_ns()-t
    it=[{k:v for k,v in row.items() if k!='ms'} for row in e.last_info['iterations']]
    assert it and it[-1]['depth']==15 and e.last_info['stats']['stop']==0
    return dict(i=i,fen=fen,n=n,ns=ns,ret=list(ret),it=it,nodes=e.last_info['stats']['nodes'])
def check(row,ref):
    for k in ['fen','ret','it','nodes']:assert row[k]==ref[k],(row,ref)
out=open(base/(arm+'.jsonl'),'x')
if arm=='pin':
    for i in range(24):
        row=run(i,0)
        print(json.dumps(row),file=out,flush=True)
    print('pin complete')
else:
    refs=[json.loads(line) for line in (base/'pin.jsonl').read_text().splitlines()]
    for n in (-3,-7):
        for i in (0,8,17):
            row=run(i,n)
            check(row,refs[i])
            print(json.dumps(row),file=out,flush=True)
        assert min(packs[n][8201:8203])>0
        print('observed',n,packs[n][8201:8203])
    orders=list(itertools.permutations([0,7,3]))
    for rep in range(6):
        elapsed={n:0 for n in orders[0]}
        for i in range(24):
            for n in orders[(rep+i)%6]:
                row=run(i,n)
                check(row,refs[i])
                print(json.dumps(dict(row,rep=rep)),file=out,flush=True)
                elapsed[n]+=row['ns']
        print(rep,elapsed,{n:elapsed[0]/v for n,v in elapsed.items()})



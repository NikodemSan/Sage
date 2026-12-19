import sys,os,ctypes as c,time,json,hashlib
from pathlib import Path
assert sys.stdin.readline().strip()=='go'
from prepare import R,read,sha,write
k=c.windll.kernel32
P=c.c_void_p
assert k.GetPriorityClass(P(-1))==64
assert k.SetProcessAffinityMask(P(-1),c.c_size_t(1<<6))
def wait():
    while (R/'PAUSE').exists():time.sleep(2)
def stage(msg):print(time.strftime('%H:%M:%S',time.gmtime()),msg,flush=True)
wait()
plan=read(R/'plan.json')
for f,h in plan['files'].items():assert sha(R/f)==h,f
for name in list(os.environ):
    if name.upper().startswith('SAGE_'):del os.environ[name]
for name in ['OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMBA_NUM_THREADS','BLIS_NUM_THREADS','NUMEXPR_NUM_THREADS']:
    os.environ[name]='1'
os.environ['NUMBA_CACHE_DIR']=str(R/'cache')
os.environ['SAGE_NUMBA_CACHE']='1'
sys.path.insert(0,str(R/'engine'))
stage('idle, affinity 6, pinned inputs verified, loading')
import numpy as np, numba, chess, zengine, zboard
def engine(size):
    return zengine.Engine(str(R/'engine/weights.npz'),tt_bits=size.bit_length()+15)
def search(e,fen,d):
    wait()
    before=e.tt[-12:][::-1].copy()
    move,score,depth=e.search(fen,3600000,3600000,max_depth=d,allow_rescue=False)
    info=e.last_info
    assert not info['stats']['stop'] and (depth==d or abs(score)>29000)
    assert chess.Move.from_uci(move) in chess.Board(fen).legal_moves
    assert e.st[zboard.ST_PLY]==0 and e.hs[e.st[zboard.ST_HISTLEN]]==zboard.compute_hash(e.bd,e.st)
    counts=dict(zip(plan['counters'],map(int,e.tt[-12:][::-1]-before)))
    for q in ('','q'):assert 0<=counts[q+'cutoffs']<=counts[q+'hits']<=counts[q+'probes']
    assert counts['stores']>=counts['replacements']+counts['fills']
    assert counts['replacements']>=counts['deep_replaced']>=0
    return dict(move=move,score=score,depth=depth,nodes=int(info['stats']['nodes']),counts=counts,
        iterations=[{k:v[k] for k in ('move','depth','nodes','score_cp')} for v in info['iterations']])
def parity():
    e=engine(128)
    f=plan['parity']['case']
    for i,fen in enumerate(f['prefix']):
        if fen.split()[1]==f['fen'].split()[1] and len(f['prefix'])-i<=6:search(e,fen,8)
        else:e.set_position(fen)
    r=search(e,f['fen'],16)
    assert r['iterations']==plan['parity']['expected'],r
    stage('verified 128 MiB parity through D16')
    return r
def run(g,size):
    e=engine(size)
    assert e.tt.nbytes==size*1048576+96
    rows=[]
    b=chess.Board(g['history'][0][0])
    for fen,own,played in g['history']:
        assert chess.Board(fen)==b
        if own:rows.append(search(e,fen,plan['depth']))
        else:e.set_position(fen)
        b.push_uci(played)
    assert len(rows)==8
    return rows
def aggregate(rows):
    return {**{k:sum(r['counts'][k] for r in rows) for k in plan['counters']},'nodes':sum(r['nodes'] for r in rows)}
stage('checking parity')
check=parity()
digest=sha(R/'plan.json')
if not (R/'verified.json').exists():
    write(R/'verified.json',dict(plan=digest,versions=[sys.version,numba.__version__,np.__version__,chess.__version__],result=check))
else:assert read(R/'verified.json')['plan']==digest
allrows={size:[] for size in plan['sizes']}
for j,g in enumerate(plan['games']):
    for size in plan['sizes']:
        wait()
        p=R/f'case-{j}-{size}.json'
        if not p.exists():
            stage(f'game {j} size {size}')
            rows=run(g,size)
            write(p,dict(plan=digest,game=j,size=size,rows=rows))
        data=read(p)
        assert data['plan']==digest and data['size']==size and data['game']==j and len(data['rows'])==8
        allrows[size].extend(data['rows'])
summary={}
for size,rows in allrows.items():
    summary[size]=dict(totals=aggregate(rows),by_game=[aggregate(rows[i:i+8]) for i in range(0,len(rows),8)],
        changed=[i for i,r in enumerate(rows) if r['move']!=allrows[128][i]['move']])
write(R/'summary.json',dict(plan=digest,results=summary))
stage('complete')


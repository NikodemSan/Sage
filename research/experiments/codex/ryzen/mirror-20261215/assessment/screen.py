"""Paired fixed-depth search comparison with independent fresh forced-root grading."""
from pathlib import Path
import sys,os,ctypes,json,hashlib,time,subprocess
for var in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMBA_NUM_THREADS'):os.environ[var]='1'
os.environ['SAGE_NUMBA_CACHE']='0'
H=Path(__file__).resolve().parent
R=H.parent
def read(p):return json.loads(p.read_bytes())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
plan=read(H/'plan.json')
cpus=plan['cpus']
s=R/'fast/run'
spec=read(s/'status.json')
candidate=R/'export/weights.npz'
sf=R.parent/'net4-search-scaling-inputs/stockfish/stockfish-windows-x86-64-avx2.exe'
def validate():
    assert spec['state']=='complete' and spec['step']==spec['total']==49536 and spec['lock']==sha(R/'fast/ready.json')
    assert spec['engine_check']['exact']==837 and spec['engine_check']['sha256']==sha(candidate)
    assert sha(R/'test.json')==plan['test'] and sha(sf)==plan['teacher']
    for arm in ['pin','new']:
        for n,h in plan['files'][arm].items():assert sha(H/arm/n)==h
    assert not os.getenv('SAGE_PARAMS')
def run(n):
    import chess,chess.engine
    cpu=cpus[n]
    kernel=ctypes.WinDLL('kernel32',use_last_error=True)
    assert kernel.SetProcessAffinityMask(ctypes.c_void_p(-1),ctypes.c_size_t(1<<cpu))
    if len(sys.argv)==2:
        return compare(n,cpu)
    arm=sys.argv[2]
    sys.path.insert(0,str(H/arm))
    import agent,zengine
    assert agent.FEATURES==dict(staged_tt=False,fast_legal=True,cache_chains=True,corrections=True,mopup=True,anti_repeat=True)
    import zeval,numpy as np
    assert agent.WEIGHTS==plan['files'][arm]['weights.npz']
    assert np.array_equal(zeval.KING_REGION,[2*(i//16)+i%8//4 if arm=='pin' else 4*(i//16)+i%8//2 for i in range(64)])
    def search(e,b):
        e.new_game()
        e.sinfo[:]=0
        t0=time.perf_counter_ns()
        move,cp,d=e.search(b.fen(),60000,90000,max_depth=plan['depth'])
        dt=time.perf_counter_ns()-t0
        stats=e.last_info['stats']
        assert not stats['stop'] and (d==plan['depth'] or (d>=4 and abs(cp)>agent.zsearch.MATE_BOUND)) and chess.Move.from_uci(move) in b.legal_moves,(b.fen(),e.last_info)
        return dict(move=move,cp=cp,depth=d,ns=dt,nodes=int(stats['nodes']))
    search(agent.ENGINE,chess.Board())
    print(json.dumps(agent.FEATURES),flush=True)
    for fen in sys.stdin:
        print(json.dumps(search(agent.ENGINE,chess.Board(fen.strip()))),flush=True)

def compare(n,cpu):
    import chess,chess.engine
    from contextlib import ExitStack
    with ExitStack() as stack:
        children={}
        for arm in (['new','pin'] if n%2 else ['pin','new']):
            c=subprocess.Popen([sys.executable,'-B',__file__,str(n),arm],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True)
            stack.callback(c.kill)
            children[arm]=c
            features=json.loads(c.stdout.readline())
        def search(c,b):
            print(b.fen(),file=c.stdin,flush=True)
            return json.loads(c.stdout.readline())
        rows=read(R/'test.json')
        records=[]
        with chess.engine.SimpleEngine.popen_uci(str(sf),creationflags=subprocess.CREATE_NO_WINDOW) as engine:
            engine.configure({'Threads':1,'Hash':32})
            for i in range(n,len(rows),len(cpus)):
                b=chess.Board(rows[i]['fen'])
                order=['pin','new'] if (len(records)+n)%2==0 else ['new','pin']
                sides={a:search(children[a],b) for a in order}
                if sides['pin']['move']!=sides['new']['move']:
                    for a in order:
                        m=b.parse_uci(sides[a]['move'])
                        grade=engine.analyse(b,chess.engine.Limit(nodes=plan['judge_nodes']),game=(n,i,a),root_moves=[m])
                        assert grade['pv'][0]==m
                        sides[a].update(judge=grade['score'].relative.score(mate_score=32000),judge_nodes=grade['nodes'],
                            judge_depth=grade['depth'],bound=bool(grade.get('upperbound') or grade.get('lowerbound')))
                records.append(dict(index=i,**sides))
        for child in children.values():
            child.stdin.close()
            assert child.wait(timeout=30)==0
    (H/f'lane-{n}.json').write_text(json.dumps(dict(cpu=cpu,agent=features,plan=sha(H/'plan.json'),
        script=sha(Path(__file__)),weights=sha(candidate),records=records),indent=1))
    print(cpu,len(records),flush=True)
if __name__=='__main__':
    validate()
    if len(sys.argv)>1:run(int(sys.argv[1]))
    else:
        pool=[subprocess.Popen([sys.executable,'-B',__file__,str(i)]) for i in range(len(cpus))]
        codes=[p.wait() for p in pool]
        assert not any(codes),codes


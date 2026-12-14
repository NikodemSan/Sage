"""SageOps six-lane decision screen. Run and verify timed phases before grading."""
from build import *
import itertools,statistics,math
import chess,chess.engine
from contextlib import ExitStack
O=R/'evidence'
SF=R.parent/'net4-search-scaling-inputs'/'stockfish'/'stockfish-windows-x86-64-avx2.exe'
def validated():
    p=read(O/'plan.json')
    assert all(sha(R/k)==h for k,h in p['files'].items())
    assert p['cpus']==CPUS and p['arms']==ARMS
    return p
def folder(i):return O/f'cpu{CPUS[i]}'
def phase_order(i,phase):
    order=list(itertools.permutations(ARMS))[i]
    return order[phase if phase<3 else 5-phase]
def ids(i,phase):
    values=list(range(i,144,6))
    return values if phase<3 else values[::-1]
def barrier(i,phase,arm,load):
    f=f'ready-{phase}.json'
    save(folder(i)/f,dict(cpu=CPUS[i],phase=phase,arm=arm,load=load))
    end=time.monotonic()+120
    while not all((folder(j)/f).exists() for j in range(6)):
        if time.monotonic()>end:raise TimeoutError('phase barrier')
        time.sleep(.01)
def worker(i,phase):
    pin(i);p=validated()
    arm=phase_order(i,phase)
    e,load=start(arm)
    import zboard as zb,numba,numpy
    cases=read(R/'timed-cases.json')
    barrier(i,phase,arm,load)
    print(arm,phase,CPUS[i],'ready',flush=True)
    rows=[]
    for index in ids(i,phase):
        c=cases[index]
        prior=prime(e,c)
        begin=time.perf_counter_ns();cpu=time.process_time_ns()
        m,s,d=e.search(c['fen'],p['soft_ms'],p['hard_ms'],allow_rescue=False)
        wall=(time.perf_counter_ns()-begin)/1e6
        elapsed=(time.process_time_ns()-cpu)/1e6
        info=e.last_info
        assert e.st[zb.ST_PLY]==0 and e.hs[e.st[zb.ST_HISTLEN]]==zb.compute_hash(e.bd,e.st)
        assert chess.Board(c['fen']).is_legal(chess.Move.from_uci(m))
        its=[{q:v[q] for q in ['move','nodes','depth','score_cp']} for v in info['iterations']]
        rows.append(dict(index=index,prime=prior,move=m,depth=d,score=s,nodes=info['stats']['nodes'],seldepth=info['stats']['seldepth'],
                         stopped=bool(info['stats']['stop']),partial=info['partial_iteration_used'],iterations=its,wall=wall,cpu=elapsed))
        print(index,m,d,round(wall,2),flush=True)
    save(folder(i)/f'phase-{phase}.json',dict(plan=sha(O/'plan.json'),arm=arm,cpu=CPUS[i],phase=phase,load=load,
        versions=[sys.version.split()[0],chess.__version__,numba.__version__,numpy.__version__],rows=rows))
def verify(i):
    p=validated();cases=read(R/'timed-cases.json');hashes={};prime_map={}
    for phase in range(6):
        path=folder(i)/f'phase-{phase}.json'
        x=read(path);hashes[path.name]=sha(path)
        assert x['arm']==phase_order(i,phase) and x['phase']==phase and x['cpu']==CPUS[i] and x['plan']==sha(O/'plan.json')
        assert [r['index'] for r in x['rows']]==ids(i,phase)
        for r in x['rows']:
            j=r['index'];c=cases[j];b=chess.Board()
            for u in c['moves']:b.push_uci(u)
            assert b.fen()==c['fen'] and b.is_legal(chess.Move.from_uci(r['move']))
            assert len(r['prime'])==3 and prime_map.setdefault(j,r['prime'])==r['prime']
            assert r['depth']==len(r['iterations'])>0 and r['wall']>0 and r['cpu']>0
            nodes=0
            for n,v in enumerate(r['iterations'],1):
                assert n==v['depth'] and nodes<v['nodes']<=r['nodes'] and b.is_legal(chess.Move.from_uci(v['move']))
                nodes=v['nodes']
            assert r['partial'] or r['move']==r['iterations'][-1]['move']
    return dict(cpu=CPUS[i],decisions=144,hashes=hashes,plan=sha(O/'plan.json'))
def pairs():
    out={}
    for i in range(6):
        assert verify(i)==read(folder(i)/'verification.json')
        for phase in range(6):
            x=read(folder(i)/f'phase-{phase}.json')
            for r in x['rows']:
                group=out.setdefault((r['index'],phase//3),{})
                assert x['arm'] not in group
                group[x['arm']]=r
    assert len(out)==288 and all(set(v)==set(ARMS) for v in out.values())
    return out
def disagreements(rows):
    return {j:sorted({rows[j,r][a]['move'] for a in ARMS for r in range(2)}) for j in range(144)
            if len({rows[j,r][a]['move'] for a in ARMS for r in range(2)})>1}
def grade_lane(i):
    pin(i);plan=validated();jobs=read(O/'jobs.json')
    assert jobs['plan']==sha(O/'plan.json') and sha(SF)==plan['sf']
    cases=read(R/'timed-cases.json')
    with chess.engine.SimpleEngine.popen_uci(str(SF),cwd=SF.parent,timeout=120) as sf:
        sf.configure({'Threads':1,'Hash':64,'UCI_ShowWDL':True})
        for j,choices in jobs['lanes'][i]:
            c=cases[j];b=chess.Board()
            for u in c['moves']:b.push_uci(u)
            assert b.fen()==c['fen']
            def grade(move):
                sf.configure({'Clear Hash':None});out={}
                with sf.analysis(b,chess.engine.Limit(depth=22),root_moves=[chess.Move.from_uci(move)]) as stream:
                    for row in stream:
                        d=row.get('depth')
                        if d not in (20,22) or not row.get('pv') or row.get('lowerbound') or row.get('upperbound'):continue
                        pv=[v.uci() for v in row['pv']]
                        assert pv[0]==move
                        score=row['score'].pov(b.turn)
                        wdl=list(row['wdl'].pov(b.turn))
                        assert sum(wdl)==1000
                        out[str(d)]=dict(cp=score.score(mate_score=10000),mate=score.mate(),wdl=wdl,nodes=row['nodes'],pv=pv)
                assert set(out)=={'20','22'}
                return out
            scores={m:grade(m) for m in choices}
            save(O/'grades'/f'{j}.json',dict(jobs=sha(O/'jobs.json'),index=j,game=c['game'],engine=sf.id,scores=scores))
def child(mode,*args):
    subprocess.run([sys.executable,'-B',str(Path(__file__)),mode,*map(str,args)],check=True,stdout=sys.stderr,creationflags=subprocess.CREATE_NO_WINDOW)
def summarize():
    validated()
    rows=pairs();lanes=[[] for _ in CPUS]
    for index,job in enumerate(disagreements(rows).items()):lanes[index%6].append(job)
    save(O/'jobs.json',dict(plan=sha(O/'plan.json'),lanes=lanes,verification=[sha(folder(i)/'verification.json') for i in range(6)]))
    (O/'grades').mkdir()
    with concurrent.futures.ThreadPoolExecutor(6) as pool:
        list(pool.map(lambda i:child('grade',i),range(6)))
    from analysis import evaluate
    print(json.dumps(evaluate(),indent=1))
if __name__=='__main__':
    mode=sys.argv[1]
    if mode=='phase':worker(int(sys.argv[2]),int(sys.argv[3]))
    elif mode=='grade':grade_lane(int(sys.argv[2]))
    elif mode=='summary':
        assert Path(sys.argv[2]).resolve()==O
        summarize()
    elif mode in ['run','verify']:
        assert Path(sys.argv[2]).resolve()==R/'engines' and Path(sys.argv[3]).resolve()==O
        i=CPUS.index(int(sys.argv[4]))
        if mode=='run':
            validated();folder(i).mkdir()
            for phase in range(6):child('phase',i,phase)
        else:print(json.dumps(verify(i)))
    else:raise ValueError(mode)


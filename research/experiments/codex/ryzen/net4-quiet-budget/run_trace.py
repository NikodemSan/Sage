"""Replay pre-lead decisions on matched state and grade changed moves."""
from window import *
import os
def freeze():
    cases=read(ROOT/'cohort.json')['cases']
    build=read(ROOT/'build.json')
    weights=[r['prior_nodes']+4*r['logged']['response']['nodes'] for r in cases]
    loads=[0]*6;lanes=[{} for _ in CPUS]
    for j in sorted(range(len(cases)),key=lambda j:-weights[j]):
        arm=cases[j]['arm']
        i=min(range(6),key=lambda i:loads[i]+(0 if arm in lanes[i] else 16000000))
        lanes[i].setdefault(arm,[]).append(j)
        loads[i]+=weights[j]+(16000000 if len(lanes[i][arm])==1 else 0)
    write(ROOT/'replay-plan.json',dict(build=sha(ROOT/'build.json'),cohort=sha(ROOT/'cohort.json'),code=sha(Path(__file__)),
        state=build['state'],lanes=lanes,loads=loads,cpus=CPUS,script=sha(ROOT/'window.py'),
        arms={'quiet_count':'Count only legal quiet moves for LMP at all eligible nodes. Normal LMR rank and other pruning.',
        'reply_full':'Oracle control. No LMR for agreed opponent response to logged move at ply one.',
        'alternate_full':'Oracle control. No LMR for alternative at root.'},
        comparison='One matched prior state. All arms get the same iteration limit and node cutoff as replay. A completed recorded search trips the stop at N+1, an interrupted one at N. Require exact original root, depth, score and nodes plus exact prior replays. Separate fewer completed iterations. Grade every changed root at 20 and 22 with full history. Count gain/loss at 40 cp both depths. No promotion on position tests.'))
    print(lanes,loads,flush=True)
def worker(i,arm):
    plan=read(ROOT/'replay-plan.json')
    assert plan['code']==sha(Path(__file__)) and plan['cohort']==sha(ROOT/'cohort.json') and plan['script']==sha(ROOT/'window.py')
    assert plan['build']==sha(ROOT/'build.json')
    build=read(ROOT/'build.json')
    assert build['history']==sha(ROOT/'history.py')
    package=ROOT/'engines'/arm
    assert all(sha(package/k)==v for k,v in build['sources'][arm].items())
    assert sha(STOCKFISH)==scout.prior.ORACLE_SHA
    pin(CPUS[i])
    for k in list(os.environ):
        if k.upper().startswith('SAGE_'):del os.environ[k]
    os.environ['NUMBA_CACHE_DIR']=str(package/f'cache-{i}')
    os.environ['NUMBA_NUM_THREADS']='1'
    os.environ['OPENBLAS_NUM_THREADS']='1'
    sys.path.insert(0,str(package))
    import history
    tables=games()
    cases=read(ROOT/'cohort.json')['cases']
    with chess.engine.SimpleEngine.popen_uci(str(STOCKFISH),cwd=STOCKFISH.parent,timeout=120) as sf:
        sf.configure({'Threads':1,'Hash':64})
        for j in plan['lanes'][i][arm]:
            c=cases[j];assert arm==c['arm']
            g=tables[c['archive']][c['round']]
            result=history.run_case(j,c,g,plan)
            assert result['reply']==c['reply']
            b=chess.Board(g['fen'])
            for m in c['prefix']:b.push_uci(m)
            assert b.fen()==c['fen']
            grades={}
            for d,v in c['grades'].items():
                known={v[key]['move']:v[key] for key in ('best','played')}
                for r in [result['ordinary'],*result['analyses'].values()]:
                    m=r['move']
                    if m not in known:known[m]=oracle_search(sf,b,chess.engine.Limit(depth=int(d)),chess.Move.from_uci(m))
                    assert not known[m]['bounded'] and known[m]['depth']>=int(d)
                grades[d]=known
            write(path('replay',j),dict(plan=sha(ROOT/'replay-plan.json'),lane=i,arm=arm,result=result,grades=grades))
            print(i,j,c['id'],result['archive_exact'],[v['move'] for v in result['analyses'].values()],flush=True)
def runlane(i):
    for arm,indices in read(ROOT/'replay-plan.json')['lanes'][i].items():
        if all(path('replay',j).exists() for j in indices):continue
        subprocess.run([sys.executable,'-B',__file__,str(i),arm],check=True)
if __name__=='__main__':
    if len(sys.argv)>1:worker(int(sys.argv[1]),sys.argv[2])
    else:
        if not (ROOT/'replay-plan.json').exists():freeze()
        with concurrent.futures.ThreadPoolExecutor(6) as ex:list(ex.map(runlane,range(6)))


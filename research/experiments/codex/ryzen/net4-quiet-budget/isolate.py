"""Post-screen attribution only, using extra work on the 11 mistakes."""
from window import *
import os,shutil
def freeze():
    old=read(ROOT/'build.json')
    summary=read(ROOT/'trace-summary.json')
    code=(ROOT/'history.py').read_text().split('    variants = {}')[0]+'''    assert exact and all(m['exact'] for m in prime)
    variants={}
    d=logged['depth']
    for name,m in [('played',played),('alternative',preferred)]:
        restore(state)
        v=search(board,3*cap+1,d,forced=m,watch=watch)
        assert v['move']==m
        variants[name]=v
    arms=[]
    if baseline['watch']['reply_survive']>0:
        arms.append(('direct',6,cap+1))
    for name,policy in [('quiet_count',4),('alternate_full',5)]:
        if plan['targets'][str(index)][name]:
            arms.append((name,policy,3*cap+1))
    for name,policy,budget in arms:
        restore(state)
        variants[name]=search(board,budget,d,watch=(*watch[:2],policy,alternate))
    return dict(id=index,reply=reply,prime=prime,ordinary=baseline,archive_exact=exact,analyses=variants)
'''
    compile(code,'isolated_history.py','exec')
    with (ROOT/'isolated_history.py').open('x',encoding='utf8',newline='') as h:h.write(code)
    packages={}
    for arm,sources in old['sources'].items():
        target=ROOT/'isolated'/arm
        target.mkdir(parents=True)
        for fn,k in sources.items():
            a=ROOT/'engines'/arm/fn
            assert sha(a)==k
            shutil.copyfile(a,target/fn)
        src=target/'zsearch.py'
        t=src.read_text()
        oldline='if sinfo[SI_W_PROMOTE] != 4:'
        assert t.count(oldline)==1
        src.write_text(t.replace(oldline,'if sinfo[SI_W_PROMOTE] != 4 and not (watch_move and sinfo[SI_W_PROMOTE] == 6):'),encoding='utf8',newline='\n')
        packages[arm]={fn:sha(target/fn) for fn in sources}
    cases=read(ROOT/'cohort.json')['cases']
    targets={str(r['index']):{a:r['arms'][a]['gain'] and r['arms'][a]['depth']<0 for a in ('quiet_count','alternate_full')} for r in summary['rows'] if not r['control'] and r['valid']}
    lanes=[('pin',[5]),('pin',[0,10]),('pin',[8,3]),('pawn-key',[4,1,2]),('pawn-key',[7]),('faster',[6,9])]
    assert sorted(j for _,jj in lanes for j in jj)==sorted(map(int,targets))
    write(ROOT/'isolate-plan.json',dict(cohort=sha(ROOT/'cohort.json'),trace=sha(ROOT/'trace-summary.json'),
        script=sha(Path(__file__)),history=sha(ROOT/'isolated_history.py'),sources=packages,state=old['state'],targets=targets,lanes=lanes,cpus=CPUS,
        method='Post hoc. Force each of the two root candidates separately at original completed depth with 3x work ceiling per search. Extend any depth-losing primary gains to original depth within 3x. Relax only LMP on each directly displaced reference reply at recorded cap plus one. Compare identical prime state. No strength inference.'))
def worker(i):
    import isolated_history
    plan=read(ROOT/'isolate-plan.json')
    assert plan['script']==sha(Path(__file__)) and plan['history']==sha(ROOT/'isolated_history.py')
    assert plan['cohort']==sha(ROOT/'cohort.json') and plan['trace']==sha(ROOT/'trace-summary.json')
    pin(CPUS[i])
    arm,indices=plan['lanes'][i]
    package=ROOT/'isolated'/arm
    assert all(sha(package/n)==k for n,k in plan['sources'][arm].items())
    for key in list(os.environ):
        if key.upper().startswith('SAGE_'):del os.environ[key]
    os.environ.update(NUMBA_CACHE_DIR=str(package/f'cache-{i}'),NUMBA_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1')
    sys.path.insert(0,str(package))
    tables=games()
    for j in indices:
        c=read(ROOT/'cohort.json')['cases'][j]
        assert c['arm']==arm
        res=isolated_history.run_case(j,c,tables[c['archive']][c['round']],plan)
        prior=read(path('replay',j))
        assert res['ordinary']['watch']==prior['result']['ordinary']['watch']
        assert res['prime']==prior['result']['prime']
        known=prior['grades']
        pos=chess.Board(c['start'])
        for m in c['prefix']:pos.push_uci(m)
        missing=set(v['move'] for v in res['analyses'].values())-known['22'].keys()
        if missing:
            assert sha(STOCKFISH)==scout.prior.ORACLE_SHA
            with chess.engine.SimpleEngine.popen_uci(str(STOCKFISH),cwd=STOCKFISH.parent,timeout=120) as sf:
                sf.configure({'Threads':1,'Hash':64})
                for m in sorted(missing):
                    for d in known:known[d][m]=oracle_search(sf,pos,chess.engine.Limit(depth=int(d)),chess.Move.from_uci(m))
        write(path('isolate',j),dict(plan=sha(ROOT/'isolate-plan.json'),lane=i,result=res,grades=known))
        print(j,[(k,v['move'],v['depth'],v['score']) for k,v in res['analyses'].items()],flush=True)
if __name__=='__main__':
    if len(sys.argv)>1:worker(int(sys.argv[1]))
    else:
        freeze()
        with concurrent.futures.ThreadPoolExecutor(6) as ex:
            list(ex.map(lambda i:subprocess.run([sys.executable,'-B',__file__,str(i)],check=True),range(6)))


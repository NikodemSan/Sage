from reference import *
def jobs():
    todo={}
    cases={**read(W/'cases.json'),**read(W/'extra-cases.json')}
    for k,c in cases.items():
        data=read(W/f'raw/live-{k}.json')
        assert data['plan']==sha(W/'live.json')
        moves={v['move'] for v in data['results'].values() if not v.get('inactive')}
        if k not in read(W/'budget.json')['arms']:continue
        new={v['move'] for v in read(W/f'raw/budget-{k}.json')['results'].values()}
        if new-moves:todo[k]=sorted(new-moves if len(moves)>1 else new|moves)
    return todo
def worker(i):
    cases={**read(W/'cases.json'),**read(W/'extra-cases.json')}
    assert ctypes.windll.kernel32.SetProcessAffinityMask(ctypes.c_void_p(-1),ctypes.c_size_t(1<<(2*i)))
    plan=read(W/'more.json')
    assert sha(sf)==plan['sf'] and plan['script']==sha(Path(__file__))
    with chess.engine.SimpleEngine.popen_uci(str(sf),cwd=sf.parent,timeout=90) as e:
        e.configure({'Threads':1,'Hash':64})
        for k in list(plan['jobs'])[i::6]:
            b=board(cases[k]['case'])
            scores={m:grade(e,b,m) for m in plan['jobs'][k]}
            write(W/f'raw/more-{k}.json',dict(plan=sha(W/'more.json'),key=k,scores=scores))
            print(k,{m:[s[d]['cp'] for d in ('20','22')] for m,s in scores.items()},flush=True)
if __name__=='__main__':
    if len(sys.argv)>1:worker(int(sys.argv[1]))
    else:
        assert sha(sf)==read(W/'reference.json')['sf']
        write(W/'more.json',dict(jobs=jobs(),sf=sha(sf),script=sha(Path(__file__)),grade=sha(W/'reference.py'),budget=sha(W/'budget.json'),design='Only additional choices plus base where needed. Retain partial decisions. Same Stockfish settings as reference.py.'))
        with concurrent.futures.ThreadPoolExecutor(6) as ex:
            list(ex.map(lambda i:subprocess.run([sys.executable,'-B',__file__,str(i)],check=True),range(6)))


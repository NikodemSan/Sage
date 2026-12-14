from reference import *
def jobs():
    todo={}
    cases={**read(W/'cases.json'),**read(W/'extra-cases.json')}
    for k,c in cases.items():
        data=read(W/f'raw/live-{k}.json')
        assert data['plan']==sha(W/'live.json')
        moves={v['move'] for v in data['results'].values() if not v.get('inactive')}
        if len(moves)>1:todo[k]=sorted(moves)
    return todo
def worker(i):
    cases={**read(W/'cases.json'),**read(W/'extra-cases.json')}
    assert ctypes.windll.kernel32.SetProcessAffinityMask(ctypes.c_void_p(-1),ctypes.c_size_t(1<<(2*i)))
    plan=read(W/'compare.json')
    assert sha(sf)==plan['sf'] and plan['script']==sha(Path(__file__))
    with chess.engine.SimpleEngine.popen_uci(str(sf),cwd=sf.parent,timeout=90) as e:
        e.configure({'Threads':1,'Hash':64})
        for k in list(plan['jobs'])[i::6]:
            b=board(cases[k]['case'])
            scores={m:grade(e,b,m) for m in plan['jobs'][k]}
            write(W/f'raw/compare-{k}.json',dict(plan=sha(W/'compare.json'),key=k,scores=scores))
            print(k,{m:[s[d]['cp'] for d in ('20','22')] for m,s in scores.items()},flush=True)
if __name__=='__main__':
    if len(sys.argv)>1:worker(int(sys.argv[1]))
    else:
        assert sha(sf)==read(W/'reference.json')['sf']
        write(W/'compare.json',dict(jobs=jobs(),sf=sha(sf),script=sha(Path(__file__)),grade=sha(W/'reference.py'),live=sha(W/'live.json'),design='All distinct changed roots and their controls. Retain partial decisions. Same Stockfish settings as reference.py.'))
        with concurrent.futures.ThreadPoolExecutor(6) as ex:
            list(ex.map(lambda i:subprocess.run([sys.executable,'-B',__file__,str(i)],check=True),range(6)))


from capture import *
from reply import board,sf,ctypes,chess
def work(i):
    p=read(W/'grade.json')
    assert sha(sf)==p['sf'] and sha(Path(__file__))==p['script']
    assert ctypes.windll.kernel32.SetProcessAffinityMask(ctypes.c_void_p(-1),ctypes.c_size_t(1<<(2*i)))
    out=[]
    with chess.engine.SimpleEngine.popen_uci(str(sf),cwd=sf.parent,timeout=90) as engine:
        engine.configure({'Threads':1,'Hash':64})
        for k,line,m in p['tasks'][i::6]:
            b=board(read(P/'cases.json')[k])
            for u in line:b.push_uci(u)
            assert chess.Move.from_uci(m) in b.legal_moves
            engine.configure({'Clear Hash':None})
            scores={}
            with engine.analysis(b,chess.engine.Limit(depth=22),root_moves=[chess.Move.from_uci(m)]) as stream:
                for v in stream:
                    if v.get('depth') not in [20,22] or not v.get('pv') or v.get('upperbound') or v.get('lowerbound'):continue
                    assert v['pv'][0].uci()==m
                    scores[str(v['depth'])]=dict(cp=v['score'].pov(b.turn).score(mate_score=10000),nodes=v['nodes'],pv=[u.uci() for u in v['pv']])
            assert len(scores)==2
            out.append(dict(k=k,line=line,fen=b.fen(),move=m,scores=scores))
            print(k,m,[v['cp'] for v in scores.values()],flush=True)
    write(W/f'raw/grade-{i}.json',dict(plan=sha(W/'grade.json'),rows=out))
if __name__=='__main__':
    if len(sys.argv)>1:work(int(sys.argv[1]))
    else:
        tasks=[]
        for k,line,moves in [('g5','','d8f6 h6e3 b7d7'),('g5','d8f6 a4a5 h6e3','f2e3 f1e2'),('g5','d8f6 a4a5 h6e3 f2e3 f6f3','d6b4 g1h2'),('g7','','d1f3 c1g5')]:
            tasks.extend([[k,line.split(),m] for m in moves.split()])
        assert sha(sf)==read(P/'reply-plan.json')['sf']
        write(W/'grade.json',dict(script=sha(Path(__file__)),sf=sha(sf),tasks=tasks,design='Follow up observed root changes, including g7 unmatched prefix as a quality check only. Compare g5 continuation pairs. Stockfish 18 one thread per position clear 64 MiB for each forced move D20 and D22, same search.'))
        with concurrent.futures.ThreadPoolExecutor(6) as ex:
            list(ex.map(lambda i:subprocess.run([sys.executable,'-B',__file__,str(i)],check=True),range(6)))


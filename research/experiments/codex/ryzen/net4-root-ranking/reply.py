"""Re-grade divergent replies with equal depth from the reply position."""
from build import *
import chess,chess.engine,ctypes
sf=R.parent/'net4-search-scaling-inputs'/'stockfish'/'stockfish-windows-x86-64-avx2.exe'
def board(c):
    b=chess.Board(c['case'].get('start',chess.STARTING_FEN))
    for m in c['case'].get('moves',c['case']['prefix']):b.push_uci(m)
    assert b.fen()==c['case']['fen']
    return b
def tasks():
    cases=read(R/'cases.json');jobs=[]
    def add(k,kind,seq,ref,sage):
        if sage==ref:return
        b=board(cases[k])
        for m in seq:b.push_uci(m)
        assert all(chess.Move.from_uci(m) in b.legal_moves for m in [ref,sage])
        jobs.append(dict(key=k,kind=kind,seq=seq,ref=ref,sage=sage,fen=b.fen()))
    for i in range(11):
        key='g'+str(i)
        c=cases[key]['case'];raw=read(R/f'raw/{key}.json')
        for name in ['played','best']:
            v=c['grades']['22'][name]
            u=v['move'];x=next(a['arms'] for a in raw['probes'] if a['move']==u)
            add(key,name,[u],v['pv'][1],x['3']['reply'])
    add('t10-0-18','continuation',['a5a4','b4c6'],'a4c4','c8h3')
    add('g6','continuation',['e6e3','d3d2','f7c4'],'c3g7','b5c6')
    for k in ['t61-4-15','t61-4-19','t61-0-15','t61-0-19']:
        raw=read(R/f'raw/{k}.json')
        for u,v in cases[k]['ref'].items():
            arm=next(a['arms'] for a in raw['probes'] if a['move']==u)
            add(k,'French',[u],v['22']['pv'][1],arm['3']['reply'])
    return jobs
def work(i):
    assert ctypes.windll.kernel32.SetProcessAffinityMask(ctypes.c_void_p(-1),ctypes.c_size_t(1<<(2*i)))
    cases=read(R/'cases.json');p=read(R/'reply-plan.json')
    assert p['sf']==sha(sf) and p['script']==sha(Path(__file__))
    with chess.engine.SimpleEngine.popen_uci(str(sf),cwd=sf.parent,timeout=90) as engine:
        engine.configure({'Threads':1,'Hash':64})
        rows=[]
        for t in p['tasks'][i::6]:
            b=board(cases[t['key']])
            for m in t['seq']:b.push_uci(m)
            assert b.fen()==t['fen']
            out={}
            for m in sorted([t['ref'],t['sage']]):
                engine.configure({'Clear Hash':None})
                scores={}
                with engine.analysis(b,chess.engine.Limit(depth=22),root_moves=[chess.Move.from_uci(m)]) as stream:
                    for a in stream:
                        if a.get('depth') not in [20,22] or not a.get('pv') or a.get('lowerbound') or a.get('upperbound'):continue
                        assert a['pv'][0].uci()==m
                        scores[str(a['depth'])]=dict(cp=a['score'].pov(b.turn).score(mate_score=10000),nodes=a['nodes'],pv=[m.uci() for m in a['pv']])
                assert len(scores)==2
                out[m]=scores
            rows.append(dict(task=t,scores=out))
        write(R/f'raw/reply-{i}.json',dict(plan=sha(R/'reply-plan.json'),rows=rows))
def verify():
    plan=read(R/'reply-plan.json');assert plan['tasks']==tasks() and plan['script']==sha(Path(__file__))
    for i in range(6):
        v=read(R/f'raw/reply-{i}.json')
        assert v['plan']==sha(R/'reply-plan.json')
        for t,r in zip(plan['tasks'][i::6],v['rows'],strict=True):
            assert r['task']==t
            for m,levels in r['scores'].items():
                for z in levels.values():
                    b=chess.Board(t['fen'])
                    assert z['pv'][0]==m
                    for u in z['pv']:b.push_uci(u)
            print(t['key'],t['kind'],t['seq'],t['ref'],t['sage'],[r['scores'][t['ref']][d]['cp']-r['scores'][t['sage']][d]['cp'] for d in ['20','22']])
if __name__=='__main__':
    if len(sys.argv)>1:
        if sys.argv[1]=='check':verify()
        else:work(int(sys.argv[1]))
    else:
        digest=sha(sf);assert digest==read(T/'plan.json')['grade_engine']
        write(R/'reply-plan.json',dict(tasks=tasks(),script=sha(Path(__file__)),sf=digest,
            design='Post hoc. Every archive disagreement between D22 first response and Sage unbounded full-depth line, plus selected E91, C00 and Alekhine branches. Force both separately at D20/22 one thread 64 MiB clear per move. Scores relative to side on turn. Compare ref minus Sage. Treat 40 cp both as meaningful.'))
        with concurrent.futures.ThreadPoolExecutor(6) as ex:
            list(ex.map(lambda i:subprocess.run([sys.executable,'-B',__file__,str(i)],check=True),range(6)))
        verify()

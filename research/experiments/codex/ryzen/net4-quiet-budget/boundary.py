"""Secondary unrestricted grades at the book exit, window entry and after the last sampled turn."""
from window import *
def freeze():
    plan=read(ROOT/'plan.json')
    positions={}
    links={}
    for s in plan['samples']:
        start=plan['tasks'][s['tasks'][0]]
        end=plan['tasks'][s['tasks'][-1]]
        links[s['id']]={}
        for label,prefix in [('book',[]),('entry',start['prefix']),('end',end['prefix']+[end['played']])]:
            key=hashlib.sha256(json.dumps([start['start'],prefix]).encode()).hexdigest()[:20]
            task=dict(start=start['start'],prefix=prefix)
            assert positions.setdefault(key,task)==task
            links[s['id']][label]=key
    write(ROOT/'boundaries.json',dict(links=links,positions=positions,code=sha(Path(__file__)),plan=sha(ROOT/'plan.json'),
        aim='Exploratory sensitivity after the primary screen. Compare unrestricted D20 and D22 within one search. From Sage perspective use both depths <= -70 cp for an existing disadvantage. Preserve all windows and the original cohort.'))
    print(len(positions),flush=True)
def worker(i):
    p=read(ROOT/'boundaries.json')
    assert sha(Path(__file__))==p['code'] and sha(STOCKFISH)==scout.prior.ORACLE_SHA
    pin(CPUS[i])
    out={}
    with chess.engine.SimpleEngine.popen_uci(str(STOCKFISH),cwd=STOCKFISH.parent,timeout=120) as sf:
        sf.configure({'Threads':1,'Hash':64})
        for k in sorted(p['positions'])[i::6]:
            t=p['positions'][k]
            b=chess.Board(t['start'])
            for m in t['prefix']:b.push_uci(m)
            assert not b.is_game_over()
            sf.configure({'Clear Hash':None})
            line={}
            with sf.analysis(b,chess.engine.Limit(depth=22)) as analysis:
                for obj in analysis:
                    if obj.get('depth') not in (20,22) or 'pv' not in obj or obj.get('lowerbound') or obj.get('upperbound'):continue
                    line[obj['depth']]=dict(white=obj['score'].white().score(mate_score=10000),nodes=obj['nodes'],pv=[m.uci() for m in obj['pv']])
            assert set(line)=={20,22},(k,line)
            out[k]=line
    write(path('boundary',i),dict(plan=sha(ROOT/'plan.json'),boundary=sha(ROOT/'boundaries.json'),rows=out))
if __name__=='__main__':
    if len(sys.argv)>1:worker(int(sys.argv[1]))
    else:
        freeze()
        with concurrent.futures.ThreadPoolExecutor(6) as ex:
            list(ex.map(lambda i:subprocess.run([sys.executable,'-B',__file__,str(i)],check=True),range(6)))


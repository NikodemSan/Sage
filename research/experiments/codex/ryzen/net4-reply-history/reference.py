from make import *
import chess,chess.engine
sf=W.parent/'net4-search-scaling-inputs'/'stockfish'/'stockfish-windows-x86-64-avx2.exe'
def board(c):
    b=chess.Board(c.get('start',chess.STARTING_FEN))
    for u in c.get('moves',c['prefix']):b.push_uci(u)
    assert b.fen()==c['fen']
    return b
def grade(e,b,m=None):
    e.configure({'Clear Hash':None})
    out={}
    with e.analysis(b,chess.engine.Limit(depth=22),root_moves=[chess.Move.from_uci(m)] if m else None) as stream:
        for r in stream:
            if r.get('depth') not in [20,22] or not r.get('pv') or r.get('upperbound') or r.get('lowerbound'):continue
            assert not m or r['pv'][0].uci()==m
            out[str(r['depth'])]=dict(cp=r['score'].pov(b.turn).score(mate_score=10000),pv=[x.uci() for x in r['pv']],nodes=r['nodes'])
    assert len(out)==2
    return out
def targets(k,c):
    v=c['case']
    line=([v['grades'][d]['played'] for d in ['20','22']] if k.startswith('g') else [c['scores'][v['played']][d] for d in ['20','22']])
    if not all(len(x['pv'])>1 for x in line) or line[0]['pv'][1]!=line[1]['pv'][1]:return None
    return line[0]['pv'][1]
def last(k):
    calls=read(W/f'raw/trace-{k}.json')['calls']
    x=[x for x in calls if x['accepted']][-1]
    return list(x['stages'].values())[-1]['reply']
def work(i):
    assert ctypes.windll.kernel32.SetProcessAffinityMask(ctypes.c_void_p(-1),ctypes.c_size_t(1<<(2*i)))
    p=read(W/'reference.json')
    assert p['sf']==sha(sf) and p['script']==sha(Path(__file__))
    cases={**read(W/'cases.json'),**read(W/'extra-cases.json')}
    with chess.engine.SimpleEngine.popen_uci(str(sf),cwd=sf.parent,timeout=90) as e:
        e.configure({'Threads':1,'Hash':64})
        for k in p['jobs'][i]:
            v=cases[k]['case'];b=board(v);out={}
            if k in p['controls']:
                free=grade(e,b)
                choices=sorted(set([v['played']]+[x['pv'][0] for x in free.values()]))
                out['free']=free;out['forced']={m:grade(e,b,m) for m in choices}
                out['regret']=[max(x[d]['cp'] for x in out['forced'].values())-out['forced'][v['played']][d]['cp'] for d in ['20','22']]
            if k in p['pairs']:
                b.push_uci(v['played'])
                ref,actual=p['pairs'][k]
                out['reply']={m:grade(e,b,m) for m in sorted([ref,actual])}
                out['gap']=[out['reply'][ref][d]['cp']-out['reply'][actual][d]['cp'] for d in ['20','22']]
            write(W/f'raw/check-{k}.json',dict(plan=sha(W/'reference.json'),key=k,**out))
            print(k,out.get('regret'),out.get('gap'),flush=True)
if __name__=='__main__':
    if len(sys.argv)>1:work(int(sys.argv[1]))
    else:
        cases={**read(W/'cases.json'),**read(W/'extra-cases.json')};pairs={};controls=['g'+str(i) for i in range(11,19)]
        for k,c in cases.items():
            ref=targets(k,c);actual=last(k)
            if ref and actual and ref!=actual:pairs[k]=[ref,actual]
        assert sha(sf)==read(P/'reply-plan.json')['sf']
        jobs=sorted(set(controls)|set(pairs),key=lambda k:(k not in controls,k not in pairs,k))
        write(W/'reference.json',dict(jobs=[jobs[i::6] for i in range(6)],controls=controls,pairs=pairs,sf=sha(sf),script=sha(Path(__file__)),design='Controls require at most 20 cp regret both depths against fresh unrestricted D20 and D22 nominees, forced separately. Compare actual final reply with stable original reference reply via independent forced branches from the exact history. Require 40 cp twice, side to move. One thread 64 MiB cleared before each search. D20 and D22 from same search.'))
        with concurrent.futures.ThreadPoolExecutor(6) as ex:
            list(ex.map(lambda i:subprocess.run([sys.executable,'-B',__file__,str(i)],check=True),range(6)))


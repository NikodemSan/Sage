"""Secondary completeness check. No changes to the original replay cohort."""
from window import *
def freeze():
    p=read(ROOT/'plan.json')
    flagged=read(ROOT/'phase-check.json')['rows']
    subset={s['id']:s['tasks'] for s in p['samples'] if s['group']=='v9' and not flagged[s['id']]['miss'] and min(flagged[s['id']]['decline'])>=70}
    assert len(subset)==18
    keys=sorted({k for v in subset.values() for k in v})
    write(ROOT/'rescan-plan.json',dict(code=sha(Path(__file__)),phase=sha(ROOT/'phase-check.json'),plan=sha(ROOT/'plan.json'),windows=subset,keys=keys,
        goal='Supplementary only. For each eligible decision, unrestricted D22 nominee with full history, then compare it with the played move in separate forced searches. Both D20 and D22 from one search per root. Flag >=40 both. Report playable subset separately. No control rate estimate.'))
    print(len(keys),flush=True)
def worker(i):
    plan=read(ROOT/'rescan-plan.json');p=read(ROOT/'plan.json')
    assert plan['code']==sha(Path(__file__)) and plan['plan']==sha(ROOT/'plan.json') and sha(STOCKFISH)==p['oracle']
    pin(CPUS[i])
    out={}
    with chess.engine.SimpleEngine.popen_uci(str(STOCKFISH),cwd=STOCKFISH.parent,timeout=120) as sf:
        sf.configure({'Threads':1,'Hash':64})
        for k in plan['keys'][i::6]:
            t=p['tasks'][k];b=chess.Board(t['start'])
            for m in t['prefix']:b.push_uci(m)
            assert b.fen()==t['fen']
            def analyze(move=None):
                sf.configure({'Clear Hash':None})
                line={}
                with sf.analysis(b,chess.engine.Limit(depth=22),root_moves=[chess.Move.from_uci(move)] if move else None) as stream:
                    for x in stream:
                        if x.get('depth') not in (20,22) or not x.get('pv') or x.get('lowerbound') or x.get('upperbound'):continue
                        pv=[m.uci() for m in x['pv']]
                        assert not move or pv[0]==move
                        line[x['depth']]=dict(cp=x['score'].pov(b.turn).score(mate_score=10000),pv=pv,nodes=x['nodes'])
                assert set(line)=={20,22}
                return line
            unrestricted=analyze()
            alt=unrestricted[22]['pv'][0]
            if alt!=t['played']:
                preferred=analyze(alt)
                actual=analyze(t['played'])
                gap=[preferred[d]['cp']-actual[d]['cp'] for d in (20,22)]
            else:preferred=actual=None;gap=[0,0]
            out[k]=dict(unrestricted=unrestricted,preferred=preferred,actual=actual,gap=gap,
                flag=min(gap)>=40,playable=min(gap)>=40 and all(-100<=v['cp']<=250 for v in preferred.values()))
    write(path('rescan',i),dict(plan=sha(ROOT/'plan.json'),rescan=sha(ROOT/'rescan-plan.json'),rows=out))
if __name__=='__main__':
    if len(sys.argv)>1:worker(int(sys.argv[1]))
    else:
        freeze()
        with concurrent.futures.ThreadPoolExecutor(6) as ex:
            list(ex.map(lambda i:subprocess.run([sys.executable,'-B',__file__,str(i)],check=True),range(6)))


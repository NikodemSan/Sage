from audit import *
import chess,chess.engine
SF=R.parent/'net4-search-scaling-inputs'/'stockfish'/'stockfish-windows-x86-64-avx2.exe'
O=R
def lane(i):
    pin(i);jobs=read(O/'jobs.json')
    assert sha(SF)==jobs['sf']
    cases=CASES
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
if __name__=='__main__':
    if len(sys.argv)==2:lane(int(sys.argv[1]))
    else:
        jobs=[[] for _ in CPUS];count=0
        for j,c in enumerate(CASES):
            if not c['test']:continue
            x=read(R/f'root/{j:03}.json')
            moves={x['ref']['m']}
            for p in x['pairs']:
                for v in p.values():
                    moves.add(v['run']['m'])
                    if 'sameDepth' in v:moves.add(v['sameDepth']['m'])
            if len(moves)>1:
                jobs[count%6].append((j,sorted(moves)))
                count+=1
        print(count,sum(len(m) for lane0 in jobs for j,m in lane0),flush=True)
        (R/'grades').mkdir()
        save(R/'jobs.json',dict(lanes=jobs,sf='c86215fa1977d53b82ed854540a4c7b025be4cd042276c85ba3de53fb9118911'))
        if count:run(__file__,'sf')

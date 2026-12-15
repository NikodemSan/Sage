from grade import *
def deep(i):
    pin(i)
    plan=read(R/'deep.json')
    assert sha(SF)==plan['sf']
    with chess.engine.SimpleEngine.popen_uci(str(SF),cwd=SF.parent,timeout=120) as sf:
        sf.configure({'Threads':1,'Hash':64,'UCI_ShowWDL':True})
        for j,m in plan['lanes'][i]:
            b=chess.Board()
            for u in CASES[j]['moves']:b.push_uci(u)
            assert b.fen()==CASES[j]['fen']
            sf.configure({'Clear Hash':None})
            out={}
            with sf.analysis(b,chess.engine.Limit(depth=26),root_moves=[chess.Move.from_uci(m)]) as stream:
                for r in stream:
                    d=r.get('depth')
                    if d not in (20,22,24,26) or not r.get('pv') or r.get('lowerbound') or r.get('upperbound'):continue
                    pv=[v.uci() for v in r['pv']]
                    assert pv[0]==m
                    score=r['score'].pov(b.turn)
                    wdl=list(r['wdl'].pov(b.turn))
                    assert sum(wdl)==1000
                    out[str(d)]=dict(cp=score.score(mate_score=10000),mate=score.mate(),wdl=wdl,nodes=r['nodes'],pv=pv)
            assert len(out)==4
            first=read(R/f'grades/{j}.json')['scores'][m]
            save(R/f'deep/{j}-{m}.json',dict(scores=out,repeat=all(out[k]==v for k,v in first.items()),id=sf.id))
if __name__=='__main__':
    if len(sys.argv)==2:deep(int(sys.argv[1]))
    else:
        games=sorted({r['j'] for r in read(R/'decisions.json') if r['group']=='target' and max(abs(r['delta20']),abs(r['delta22']))>=3})
        q=sorted([(v['22']['nodes'],j,m) for j in games for m,v in read(R/f'grades/{j}.json')['scores'].items()],reverse=True)
        print(games,len(q),flush=True)
        save(R/'deep.json',dict(criterion='exploratory. all moves in target games with absolute D20 or D22 expected score change >=3 points',sf=sha(SF),
           lanes=[[(j,m) for n,j,m in q[i::6]] for i in range(6)]))
        (R/'deep').mkdir()
        run(__file__,'deep')

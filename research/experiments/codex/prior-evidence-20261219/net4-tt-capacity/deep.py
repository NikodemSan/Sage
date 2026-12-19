from grade import *
def lane(i):
    assert ctypes.windll.kernel32.SetProcessAffinityMask(ctypes.c_void_p(-1),ctypes.c_size_t(1<<(2*i)))
    jobs=read(R/'deep-plan.json')
    assert sha(SF)==expected==jobs['sf']
    with chess.engine.SimpleEngine.popen_uci(str(SF),cwd=SF.parent,timeout=120) as sf:
        sf.configure({'Threads':1,'Hash':64,'UCI_ShowWDL':True})
        for j,u in jobs['lanes'][i]:
            c=jobs['cases'][j]; b=chess.Board(c['start'])
            for m in c['history']:b.push_uci(m)
            assert b==chess.Board(c['fen'])
            p=R/'deep'/f'{j}-{u}.json'
            if p.exists():continue
            sf.configure({'Clear Hash':None})
            scores={}
            with sf.analysis(b,chess.engine.Limit(depth=28),root_moves=[chess.Move.from_uci(u)]) as stream:
                for x in stream:
                    d=x.get('depth')
                    if d not in (20,22,24,26,28) or not x.get('pv') or x.get('lowerbound') or x.get('upperbound'):continue
                    pv=[a.uci() for a in x['pv']]
                    wdl=list(x['wdl'].pov(b.turn))
                    assert pv[0]==u and sum(wdl)==1000
                    scores[str(d)]=dict(cp=x['score'].pov(b.turn).score(mate_score=10000),wdl=wdl,nodes=x['nodes'],pv=pv)
            assert len(scores)==5
            write(p,dict(position=j,move=u,scores=scores,engine=sf.id))

if __name__=='__main__':
    if len(sys.argv)>1:lane(int(sys.argv[1]))
    else:
        procs=[subprocess.Popen([sys.executable,'-B',__file__,str(i)]) for i in range(6)]
        assert [p.wait() for p in procs]==[0]*6

from prepare import *
import sys,ctypes,subprocess,collections,statistics,chess,chess.engine
SF=R.parent/'net4-search-scaling-inputs'/'stockfish'/'stockfish-windows-x86-64-avx2.exe'
expected='c86215fa1977d53b82ed854540a4c7b025be4cd042276c85ba3de53fb9118911'
plan=read(R/'plan.json');digest=sha(R/'plan.json')
ext=R.parent/'net4-occupancy-v9-120p05'/'evidence'
def load():
    assert read(R/'state.json')['code']==0
    for f,h in plan['files'].items():assert sha(R/f)==h
    v=read(R/'verified.json')
    assert v['plan']==digest and v['result']['iterations']==plan['parity']['expected']
    summary=read(R/'summary.json')
    assert summary['plan']==digest
    cases=[]
    def agg(rows):
        return dict(nodes=sum(r['nodes'] for r in rows),**{k:sum(r['counts'][k] for r in rows) for k in plan['counters']})
    for j,g in enumerate(plan['games']):
        p=ext/('cpu'+str(g['cpu']))/'match.jsonl'
        assert sha(p)==g['digest']
        h=[[m['request']['fen'],m['engine']=='pin',m['response']['move']] for m in map(json.loads,p.read_bytes().splitlines()) if m['event']=='move' and m['pair']==g['pair']]
        assert g['history']==h[:16]
        b=chess.Board(h[0][0])
        for fen,own,u in h[:16]:
            assert b==chess.Board(fen)
            if own:cases.append(dict(start=h[0][0],history=[m.uci() for m in b.move_stack],fen=fen,choices={}))
            b.push_uci(u)
    assert len(cases)==48
    for size,s in summary['results'].items():
        allrows=[]
        for j in range(6):
            data=read(R/f'case-{j}-{size}.json')
            assert data['game']==j and data['size']==int(size) and data['plan']==digest
            assert len(data['rows'])==8 and agg(data['rows'])==s['by_game'][j]
            for row in data['rows']:
                c=cases[len(allrows)]
                assert len(row['iterations'])==row['depth']==18
                assert row['iterations'][-1]==dict(move=row['move'],nodes=row['nodes'],score_cp=row['score'],depth=18)
                c['choices'][size]=row['move']
                assert chess.Move.from_uci(row['move']) in chess.Board(c['fen']).legal_moves
                allrows.append(row)
        assert agg(allrows)==s['totals']
    for size,s in summary['results'].items():
        assert s['changed']==[i for i,c in enumerate(cases) if c['choices'][size]!=c['choices']['128']]
    return cases
def lane(i):
    assert ctypes.windll.kernel32.SetProcessAffinityMask(ctypes.c_void_p(-1),ctypes.c_size_t(1<<(2*i)))
    jobs=read(R/'grading.json')
    assert sha(SF)==expected==jobs['sf']
    with chess.engine.SimpleEngine.popen_uci(str(SF),cwd=SF.parent,timeout=120) as sf:
        sf.configure({'Threads':1,'Hash':64,'UCI_ShowWDL':True})
        for j,u in jobs['lanes'][i]:
            c=jobs['cases'][j]; b=chess.Board(c['start'])
            for m in c['history']:b.push_uci(m)
            assert b==chess.Board(c['fen'])
            p=R/'grades'/f'{j}-{u}.json'
            if p.exists():continue
            sf.configure({'Clear Hash':None})
            scores={}
            with sf.analysis(b,chess.engine.Limit(depth=24),root_moves=[chess.Move.from_uci(u)]) as stream:
                for x in stream:
                    d=x.get('depth')
                    if d not in (20,22,24) or not x.get('pv') or x.get('lowerbound') or x.get('upperbound'):continue
                    pv=[a.uci() for a in x['pv']]
                    wdl=list(x['wdl'].pov(b.turn))
                    assert pv[0]==u and sum(wdl)==1000
                    scores[str(d)]=dict(cp=x['score'].pov(b.turn).score(mate_score=10000),wdl=wdl,nodes=x['nodes'],pv=pv)
            assert len(scores)==3
            write(p,dict(position=j,move=u,scores=scores,engine=sf.id))
def check():
    cases=load();jobs=read(R/'grading.json')
    assert cases==jobs['cases'] and sha(R/'grade.py')==jobs['script']
    diffs={}
    for j,c in enumerate(cases):
        choices=c['choices']
        if len(set(choices.values()))<2:continue
        for u in set(choices.values()):
            x=read(R/'grades'/f'{j}-{u}.json')
            assert x['position']==j and x['move']==u
            for d,item in x['scores'].items():
                b=chess.Board(c['fen'])
                assert item['pv'][0]==u
                for m in item['pv']:b.push_uci(m)
                w,draw,l=item['wdl']
                assert w+draw+l==1000
                diffs[j,u,d]=(w+draw/2)/10
    out={}
    for size in ['64','256','512']:
        out[size]={}
        for d in ['20','22','24']:
            v=[round(diffs.get((i,c['choices'][size],d),0)-diffs.get((i,c['choices']['128'],d),0),4) for i,c in enumerate(cases)]
            g=[statistics.mean(v[i:i+8]) for i in range(0,48,8)]
            out[size][d]=dict(gain=sum(x>0 for x in v),loss=sum(x<0 for x in v),mean=statistics.mean(v),game_mean=g,delta=v)
            print(size,d,out[size][d]['gain'],out[size][d]['loss'],round(statistics.mean(v),4),[round(y,2) for y in g])
    if (R/'quality.json').exists():assert read(R/'quality.json')==out
    else:write(R/'quality.json',out)
if __name__=='__main__':
    if len(sys.argv)>1:
        if sys.argv[1]=='check':check()
        else:lane(int(sys.argv[1]))
    else:
        cases=load()
        todo=[(i,u) for i,c in enumerate(cases) if len(set(c['choices'].values()))>1 for u in sorted(set(c['choices'].values()))]
        print('verified',len(cases),'cases, grading',len(todo),'moves on',len(set(i for i,u in todo)),'positions',flush=True)
        if not (R/'grading.json').exists():
            (R/'grades').mkdir(exist_ok=True)
            write(R/'grading.json',dict(sf=expected,plan=digest,cases=cases,script=sha(R/'grade.py'),lanes=[todo[i::6] for i in range(6)],depths=[20,22,24],primary='D24 expected score percentage points, equal weight per game. Screen if positive at D22 and D24 and D24 positive excluding any one game.'))
        procs=[subprocess.Popen([sys.executable,'-B',__file__,str(i)]) for i in range(6)]
        assert [p.wait() for p in procs]==[0]*6
        check()


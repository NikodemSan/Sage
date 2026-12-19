"""Check the clean replay and grade all distinct choices."""
from grade import *
from equal import O,P
from pathlib import Path
import time,math
SIZES=['128','64','256','512']
def inputs():
    pp=read(P)
    assert sha(R/'equal.py')==pp['script'] and sha(R/'EQUAL.md')==pp['protocol']
    src=R.parent/'net4-pawn-key-v9-120p05/evidence'
    cases=[]; rows=collections.defaultdict(list); info={}
    for key in SIZES:
        for f,h in pp['files'][key].items():assert sha(O/key/f)==h
        cold=read(O/f'cold-{key}.json')
        assert cold['plan']==sha(P)
        info[key]=dict(init=cold['init'],peak=cold['peakWorkingMiB'],commit=cold['peakCommitMiB'])
    for i,g in enumerate(pp['games']):
        p=src/('cpu'+str(g['cpu']))/'match.jsonl'
        assert sha(p)==g['digest']
        h=[[m['request']['fen'],m['engine']=='pin',m['response']['move']] for m in map(json.loads,p.read_bytes().splitlines()) if m['event']=='move' and m['pair']==g['pair']]
        assert h[:20]==g['history']
        b=chess.Board(h[0][0])
        for fen,own,u in h[:20]:
            assert b==chess.Board(fen)
            if own:cases.append(dict(start=h[0][0],history=[m.uci() for m in b.move_stack],fen=fen,choices={}))
            b.push_uci(u)
        for phase in range(8):
            data=read(O/f'result-{phase}-{i}.json')
            assert data['plan']==sha(P) and data['cpu']==2*i and data['size']==pp['arms'][i][phase] and data['phase']==phase
            assert data['verifiedTurns']==(8 if phase<4 else 1) and len(data['rows'])==10
            size=str(data['size']);key=size+'-'+str(phase//4)
            info[size]['peak']=max(info[size]['peak'],data['peakWorkingMiB'])
            info[size]['commit']=max(info[size]['commit'],data['peakCommitMiB'])
            for j,r in enumerate(data['rows']):
                case=cases[10*i+j]
                assert case['fen']==r['fen'] and r['depth']>0 and r['nodes']>0
                assert chess.Move.from_uci(r['move']) in chess.Board(r['fen']).legal_moves
                assert r['depth']==r['iterations'][-1]['depth']
                case['choices'][key]=r['move']
                rows[key].append(r)
    assert len(cases)==60 and all(len(c['choices'])==8 for c in cases)
    for k in SIZES:
        allrows=rows[k+'-0']+rows[k+'-1']
        agg=lambda a:sum(r[a] for r in allrows)
        info[k].update(nodes=agg('nodes'),nps=1000*agg('nodes')/agg('elapsed'),meanDepth=agg('depth')/120,
            avg_ms=agg('elapsed')/120,maximum_ms=max(r['elapsed'] for r in allrows),min_ms=min(r['elapsed'] for r in allrows),
            partial=agg('partial'),stop=agg('stop'),cpu_frac=agg('cpu_ms')/agg('elapsed'),
            repeat_changes=sum(c['choices'][k+'-0']!=c['choices'][k+'-1'] for c in cases))
    return cases,info
def queue(cases,deep=False):
    jobs=[]
    for j,c in enumerate(cases):
        moves=sorted(set(c['choices'].values()))
        if len(moves)<2:continue
        if deep:
            def spread(d):
                def score(u):
                    w,dr,l=read(O/'grades'/f'{j}-{u}.json')['scores'][str(d)]['wdl']
                    return w+dr/2
                ss=list(map(score,moves))
                return max(ss)-min(ss)
            if max(map(spread,(20,22,24)))<50:continue
        jobs.extend((j,u) for u in moves)
    mode='deep' if deep else 'grades'
    folder=O/mode;folder.mkdir(exist_ok=True)
    jobfile=O/(mode+'.json')
    task=dict(sf=expected,source=sha(P),script=sha(R/'score.py'),cases=cases,
        lanes=[jobs[i::6] for i in range(6)],depth=28 if deep else 24)
    if not jobfile.exists():write(jobfile,task)
    task=read(jobfile)
    assert task['script']==sha(R/'score.py') and task['cases']==cases
    print(mode,len(jobs),'moves in',len(set(j for j,u in jobs)),'positions',flush=True)
    if not all((folder/f'{j}-{u}.json').exists() for j,u in jobs):
        ps=[subprocess.Popen([sys.executable,'-B',__file__,mode,str(i)]) for i in range(6)]
        assert [p.wait() for p in ps]==[0]*6
def grade_lane(mode,i):
    assert ctypes.windll.kernel32.SetProcessAffinityMask(ctypes.c_void_p(-1),ctypes.c_size_t(1<<(2*i)))
    jobs=read(O/(mode+'.json'))
    assert sha(SF)==expected==jobs['sf']
    with chess.engine.SimpleEngine.popen_uci(str(SF),cwd=SF.parent,timeout=180) as sf:
        sf.configure({'Threads':1,'Hash':64,'UCI_ShowWDL':True})
        for j,u in jobs['lanes'][i]:
            c=jobs['cases'][j]; b=chess.Board(c['start'])
            for m in c['history']:b.push_uci(m)
            assert b==chess.Board(c['fen'])
            p=O/mode/f'{j}-{u}.json'
            if p.exists():continue
            sf.configure({'Clear Hash':None})
            scores={}
            with sf.analysis(b,chess.engine.Limit(depth=jobs['depth']),root_moves=[chess.Move.from_uci(u)]) as stream:
                for x in stream:
                    d=x.get('depth')
                    if d not in (20,22,24,26,28) or not x.get('pv') or x.get('lowerbound') or x.get('upperbound'):continue
                    pv=[a.uci() for a in x['pv']]
                    wdl=list(x['wdl'].pov(b.turn))
                    assert pv[0]==u and sum(wdl)==1000
                    scores[str(d)]=dict(cp=x['score'].pov(b.turn).score(mate_score=10000),wdl=wdl,nodes=x['nodes'],pv=pv)
            assert len(scores)==(5 if mode=='deep' else 3)
            write(p,dict(position=j,move=u,scores=scores,engine=sf.id))
def review(cases,info):
    values={};n_pv=0
    for mode in ('grades','deep'):
        for lane_data in read(O/(mode+'.json'))['lanes']:
            for j,u in lane_data:
                p=O/mode/f'{j}-{u}.json'
                g=read(p)
                assert g['position']==j and g['move']==u
                if mode=='deep':
                    ref=read(O/'grades'/p.name)['scores']
                    assert all(g['scores'][d]==v for d,v in ref.items())
                for d,v in g['scores'].items():
                    b=chess.Board(cases[j]['fen'])
                    for m in v['pv']:b.push_uci(m)
                    n_pv+=1
                    assert v['pv'][0]==u and sum(v['wdl'])==1000
                    w,dr,l=v['wdl']
                    values[j,u,d]=(w+dr/2)/10
    out=dict(performance=info,verified_pvs=n_pv,quality={})
    for k in SIZES[1:]:
        qs={}
        for d in ['20','22','24','sensitivity']:
            def score(j,u):
                dd='28' if (j,u,'28') in values else '24'
                if len(set(cases[j]['choices'].values()))==1:return 0
                return values[j,u,dd if d=='sensitivity' else d]
            arrays=[]
            for rep in ['-0','-1']:
                delta=[]
                for j,c in enumerate(cases):
                    a,b=[c['choices'][s+rep] for s in [k,'128']]
                    delta.append(round(score(j,a)-score(j,b),4))
                arrays.append(delta)
            dm=[(a+b)/2 for a,b in zip(*arrays)]
            bygame=[statistics.mean(dm[i:i+10]) for i in range(0,60,10)]
            qs[d]=dict(mean=statistics.mean(dm),passes=list(map(statistics.mean,arrays)),bygame=bygame,
                        omit=[statistics.mean(bygame[:i]+bygame[i+1:]) for i in range(6)],
                        deltas=arrays,gains=sum(x>0 for row in arrays for x in row),losses=sum(x<0 for row in arrays for x in row))
        qs['advance']=min(qs['22']['passes']+qs['24']['passes']+qs['24']['omit'])>0
        qs['changed']=sum(c['choices'][k+r]!=c['choices']['128'+r] for c in cases for r in ['-0','-1'])
        out['quality'][k]=qs
        print(k,'advance=',qs['advance'],{d:[round(x,3) for x in v['passes']] for d,v in qs.items() if isinstance(v,dict)})
    if not (O/'summary.json').exists():write(O/'summary.json',out)
    else:assert read(O/'summary.json')==out
if __name__=='__main__':
    if len(sys.argv)>1:grade_lane(sys.argv[1],int(sys.argv[2]))
    else:
        c,info=inputs()
        print(info,flush=True)
        queue(c)
        queue(c,True)
        review(c,info)


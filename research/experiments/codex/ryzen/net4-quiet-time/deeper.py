"""Post hoc check of whether large cp changes moved plausible game outcomes."""
from grade import *
from pathlib import Path
def freeze():
    s=read('summary.json')
    wanted={}
    for r in s['results']:
        if not r['different']:continue
        i=r['index'];g=wanted.setdefault(i,dict(moves=[],depth=24))
        g['moves']=sorted(set(g['moves']+[r['pin'],r['candidate']]))
        if r['sign']:g['depth']=26
    lanes=[[] for _ in CPUS];costs=[0]*6
    for i,t in sorted(wanted.items(),key=lambda it:(-it[1]['depth'],-len(it[1]['moves']),it[0])):
        k=min(range(6),key=lambda k:costs[k])
        lanes[k].append(dict(index=i,**t));costs[k]+=len(t['moves'])*(3 if t['depth']==26 else 1)
    write('deeper-plan.json',dict(primary=sha(ROOT/'summary.json'),harness=sha(Path(__file__)),lanes=lanes,
          note='Post hoc sensitivity, no change to gate. Force every distinct disagreement move through D24. For seven positions with original 40cp differences at D20 and D22 in either repeat, extend to D26. Report reference WDL from mover perspective as a model output only. Same hash and threads.'))
def worker(i):
    pin(i)
    plan=read('deeper-plan.json')
    assert sha(Path(__file__))==plan['harness'] and sha(SF)==read('plan.json')['grade_engine']
    cases=read('timed-cases.json')
    with chess.engine.SimpleEngine.popen_uci(str(SF),cwd=SF.parent,timeout=120) as sf:
        sf.configure({'Threads':1,'Hash':64,'UCI_ShowWDL':True})
        for t in plan['lanes'][i]:
            j=t['index'];c=cases[j];b=chess.Board()
            for m in c['moves']:b.push_uci(m)
            assert b.fen()==c['fen']
            scores={}
            for u in t['moves']:
                sf.configure({'Clear Hash':None})
                levels={}
                with sf.analysis(b,chess.engine.Limit(depth=t['depth']),root_moves=[chess.Move.from_uci(u)]) as stream:
                    for row in stream:
                        d=row.get('depth')
                        if d not in (24,26) or not row.get('pv') or row.get('lowerbound') or row.get('upperbound'):continue
                        assert row['pv'][0].uci()==u
                        w=row['wdl'].pov(b.turn)
                        levels[d]=dict(cp=row['score'].pov(b.turn).score(mate_score=10000),pv=[m.uci() for m in row['pv']],
                            nodes=row['nodes'],wdl=list(w),expected=w.expectation())
                assert set(levels)==set(range(24,t['depth']+1,2))
                scores[u]=levels
            write(f'raw/deep-{j}.json',dict(plan=sha(ROOT/'deeper-plan.json'),scores=scores,index=j))
def summarize():
    p=read('deeper-plan.json')
    assert p['primary']==sha(ROOT/'summary.json')
    out=[];hashes={}
    for r in read('summary.json')['results']:
        if not r['different']:continue
        i=r['index'];f=f'raw/deep-{i}.json'
        v=read(f);hashes[f]=sha(ROOT/f)
        assert v['index']==i and v['plan']==sha(ROOT/'deeper-plan.json')
        x=dict(eco=r['eco'],index=i,repeat=r['repeat'],primary=r['sign'],flagged=r['flagged'])
        for d in (['24','26'] if '26' in v['scores'][r['pin']] else ['24']):
            a,b=[v['scores'][r[k]][d] for k in ARMS]
            for o in (a,b):
                w,dr,l=o['wdl'];assert w+dr+l==1000 and abs((w+dr*.5)/1000-o['expected'])<1e-7
            x[d]=dict(cp=[a['cp'],b['cp']],delta=b['cp']-a['cp'],expected=[a['expected'],b['expected']],wdl_change=b['expected']-a['expected'])
        out.append(x)
        if r['sign']:print(x)
    print('D24',sum(v['24']['delta'] for v in out)/288,sum(v['24']['wdl_change'] for v in out)/288)
    result=dict(hashes=hashes,rows=out,plan=sha(ROOT/'deeper-plan.json'))
    if (ROOT/'deeper.json').exists():assert read('deeper.json')==result
    else:write('deeper.json',result)
if __name__=='__main__':
    if len(sys.argv)>1:
        if sys.argv[1]=='check':summarize()
        else:worker(int(sys.argv[1]))
    else:
        freeze()
        with concurrent.futures.ThreadPoolExecutor(6) as ex:
            list(ex.map(lambda i:subprocess.run([sys.executable,'-B',__file__,str(i)],check=True),range(6)))
        summarize()


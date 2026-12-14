"""Post hoc matched replays. Keep every original aspiration prefix."""
from archive import *
from detail_build import load_engine
def selected(key,c):
    if key.startswith('g'):return c['case']['preferred']
    return 'a5a4' if key.startswith('t10') else 'b7a8'
def play(rec,rows,j,mode):
    import zboard as zb,zsearch as zs
    args=tuple(v.copy() if hasattr(v,'shape') and (i<=19 or i==23) else v for i,v in enumerate(rec.saved))
    s=args[9];args[10][0]=time.perf_counter()+90
    s[12]=0;s[66]=j+1;s[67]=mode
    outcome=int(rec.orig(*args))
    assert s[68]==1 and bool(s[1])==(mode!=9)
    trace=parse(s)
    assert trace[:j]==rows[:j]
    a=trace[j]
    assert all(a[k]==rows[j][k] for k in fields[:8]+['before','incumbent','history','movescore','ttm','ttd','tts','flag'])
    if mode==0:assert a==rows[j]
    if mode==9:
        return dict(first=a,move=zb.move_to_uci(int(s[3])) if s[3] else None,score=outcome,complete=args[7]<outcome<args[8],nodes=int(s[0]),tail=trace[j:])
    line=[]
    for h in range(int(s[zs.TREE+100])):
        start=zs.TREE+101+9*h
        x=dict(zip('move depth rank red stage score alpha beta actual'.split(),map(int,s[start:start+9]),strict=True))
        x['move']=zb.move_to_uci(x['move']);line.append(x)
    return dict(first=a,line=line)
def onecase(e,key,c,plan):
    import zsearch as zs
    prev=read(R/f'raw/{key}.json')
    assert sha(R/f'raw/{key}.json')==plan['prior'][key]
    d=prev['original']['depth'];u=selected(key,c)
    if key.startswith('g'):
        prior,run=prime.run_case(int(key[1:]),c['case'],c['game'],read(R/'plan.json'))
    else:prior,run=timed(c,e)
    assert prior==prev['prime']
    rec=Recorder(d);zs.negamax=rec
    try:result=run()
    finally:zs.negamax=rec.orig
    if key.startswith('g'):assert result[-1]
    assert prev['trace']==rec.calls
    call=[t for t in rec.calls if t['depth']==d][-1];rows=call['stages']
    j=next(i for i,v in enumerate(rows) if v['move']==u)
    base=rows[j]
    if base['stage']==2:modes=[0,3]
    else:modes=[0,1,3,6,7,8,9]+([5] if base['exit']==2 else [])
    arms={str(mode):play(rec,rows,j,mode) for mode in modes}
    old=next(p for p in prev['probes'] if p['index']==j)
    for k in ['0','1','3']:
        if k in old['arms']:assert old['arms'][k]==arms[k]['first']
    if '9' in arms:assert arms['9']['first']==arms['6']['first']
    write(R/f'raw/detail-{key}.json',dict(plan=sha(R/'detail-plan.json'),id=key,index=j,move=u,arms=arms))
    print(key,u,'alpha',base['alpha'],[(k,v['first']['score'],v['first']['after']-v['first']['before']) for k,v in arms.items()],flush=True)
if __name__=='__main__':
    cases=read(R/'cases.json')
    if len(sys.argv)>1:
        i=int(sys.argv[1]);keys=sys.argv[2:];p=read(R/'detail-plan.json')
        assert all(sha(R/f)==d for f,d in p['scripts'].items())
        arms={cases[k]['case'].get('arm','pin') for k in keys}
        assert len(arms)==1
        e=load_engine(arms.pop(),i)
        for key in keys:onecase(e,key,cases[key],p)
    else:
        lanes=read(R/'plan.json')['lanes']
        for j,key in enumerate(k for k in cases if k.startswith('t')):lanes[j%3].insert(0,key)
        write(R/'detail-plan.json',dict(lanes=lanes,prior={k:sha(R/f'raw/{k}.json') for k in cases},
            scripts={k:sha(R/k) for k in ['detail_build.py','detail-build.json','detail.py','archive.py','probe.py','build.py','cases.json','prime.py','plan.json']},
            method='For the first stage of the reference alternative in all eleven original errors, a5a4 in E91 and b7a8 in C00, verify the full trace then test finite PV windows at full depth. 5 bypasses only the child TT score cutoff for a one-node return. 6 uses current alpha and beta. 7 uses alpha to alpha+2. 8 uses alpha-25 to beta. 9 continues the same aspiration call after 6, without a second re-search. 0, 1 and 3 repeat the earlier controls with line tracing. Extra node budget, no strength inference.'))
        with concurrent.futures.ThreadPoolExecutor(6) as ex:
            list(ex.map(lambda v:subprocess.run([sys.executable,'-B',__file__,str(v[0]),*v[1]],check=True),enumerate(lanes)))


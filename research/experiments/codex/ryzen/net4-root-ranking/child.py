from archive import *
from child_build import child_engine
def evaluate(rec,j=None,mode=0):
    import zboard as zb
    args=tuple(v.copy() if hasattr(v,'shape') and (i<=19 or i==23) else v for i,v in enumerate(rec.saved))
    s=args[9];args[10][0]=time.perf_counter()+90
    s[12]=0;s[69]=1
    if j is not None:s[66]=j+1;s[67]=mode
    score=int(rec.orig(*args))
    assert bool(s[68])==(j is not None)
    rows=parse(s)
    if j is not None and mode!=9:
        assert s[1] and len(rows)==j+1
        return dict(rows=rows)
    assert not s[1]
    return dict(rows=rows,first_score=int(s[71]),first_nodes=int(s[72]),nodes=int(s[0]),move=zb.move_to_uci(int(s[3])) if s[3] else None,score=score,accepted=args[7]<score<args[8])
def run(e,key,c,p):
    import zsearch as zs
    prev=read(R/f'raw/{key}.json')
    assert sha(R/f'raw/{key}.json')==p['prior'][key]
    if key.startswith('g'):
        prior,search=prime.run_case(int(key[1:]),c['case'],c['game'],read(R/'plan.json'))
        reply=c['case']['grades']['22']['played']['pv'][1]
    else:
        prior,search=timed(c,e);reply='d2b4'
    assert prior==prev['prime']
    rec=Recorder(prev['original']['depth']);zs.negamax=rec
    try:out=search()
    finally:zs.negamax=rec.orig
    if key.startswith('g'):assert out[-1]
    assert prev['trace']==rec.calls
    root=prev['trace'][-1]['stages'][0];o=prev['original']
    assert root['move']==o['move']
    check=evaluate(rec)
    assert (check['first_nodes'],check['first_score'])==(root['after'],root['score'])
    assert (check['move'],check['score'],check['nodes'])==(o['move'],o['score'],o['nodes'])
    rows=check['rows']
    hits=[i for i,x in enumerate(rows) if x['move']==reply]
    results={}
    if hits:
        j=hits[0]
        for m in [0,1,3,6,9]:
            res=evaluate(rec,j,m)
            assert res['rows'][:j]==rows[:j]
            a=res['rows'][j];base=rows[j]
            assert all(a[k]==base[k] for k in fields[:8]+['before','incumbent','history','movescore'])
            if m==0:assert a==base
            if m==9:assert a==results['6']['rows'][j]
            results[str(m)]=res
        print(key,reply,j,rows[j]['rank'],rows[j]['red'],rows[j]['alpha'],[s['rows'][j]['score'] for s in results.values()],results['9']['move'],results['9']['accepted'],flush=True)
    else:print(key,'no reply',reply,flush=True)
    write(R/f'raw/child-{key}.json',dict(plan=sha(R/'child-plan.json'),id=key,check=check,reply=reply,hits=hits,arms=results))
if __name__=='__main__':
    data=read(R/'cases.json')
    if len(sys.argv)>1:
        i=int(sys.argv[1]);keys=sys.argv[2:];p=read(R/'child-plan.json')
        assert all(sha(R/k)==v for k,v in p['scripts'].items())
        e=child_engine(data[keys[0]]['case'].get('arm','pin'),i)
        for key in keys:run(e,key,data[key],p)
    else:
        jobs=[['t61-4-15','t61-4-19'],['g0'],['g1'],['g5'],['g7'],['g8']]
        write(R/'child-plan.json',dict(jobs=jobs,scripts={f:sha(R/f) for f in ['child_build.py','child-build.json','child.py','prime.py','archive.py','build.py','probe.py','plan.json','cases.json']},
            prior={k:sha(R/f'raw/{k}.json') for group in jobs for k in group},
            design='Post hoc. Test all five material reply disagreements on the archived played moves plus the C00 counter at D15 and D19. Replay to the first actual search of the reference reply below the incumbent in the final accepted root call. 0 control, 1 depth only, 3 unrestricted wide PV at full depth, 6 normal available PV window at full depth, 9 same as 6 then finish root call. Report all cases including any missing reply, cutoff or aspiration failure. No match inference.'))
        with concurrent.futures.ThreadPoolExecutor(6) as ex:
            list(ex.map(lambda v:subprocess.run([sys.executable,'-B',__file__,str(v[0]),*v[1]],check=True),enumerate(jobs)))


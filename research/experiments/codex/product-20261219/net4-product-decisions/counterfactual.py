"""Recreate prefix state for selected historical decisions. Never changes playing engines."""
from pathlib import Path
from collections import defaultdict,Counter
import contextlib,copy,sys,os,subprocess,time,json
import chess
from inventory import R,CPUS,roots,read,sha,store
from survey2 import screen,exclusive,now,pack,unpack,query,DEEP
from diagnose import targets,rows
from build_replay import TARGET
OUT=R/'replays'
def frozen():
    files=('PLAN.md','READOUT.md','lock2.json','inventory.json','games.json','modules.json','counterfactual.py',
           'diagnose.py','targets.json','survey-report.json','verified.json','decisions.json','survey2.py','build_replay.py')
    out={f:sha(R/f) for f in files}
    for name,h in read(R/'modules.json')['files'].items():assert sha(TARGET/name)==h
    return out
def workspace():
    data=rows()
    sel=targets(data)
    assert len(sel)>=12 and sel==read(R/'targets.json')
    pick={(int(i),k):key for i,event in sel.items() for key,k in event.items() if k is not None}
    verdicts=defaultdict(dict)
    for x in data:
        ix=(x['round'],x['decision']['ply'])
        if ix in pick:
            assert (x['primary'] and pick[ix]=='event') or (x['control'] and pick[ix]=='control')
            verdicts[ix[0]][ix[1]]=dict(role=pick[ix],played=x['decision']['move'],alt=x['alt'],values=x['second'])
    assert sum(map(len,verdicts.values()))==len(pick)
    jobs={str(cpu):[] for cpu in CPUS}
    costs={str(cpu):0 for cpu in CPUS}
    work=[]
    for g in read(R/'games.json'):
        i=g['round']
        if i not in verdicts:continue
        target=verdicts[i]
        cost=sum((d['nodes'] or 0)*(4 if d['ply'] in target else 1) for d in g['timeline']
                 if d['ply']<=max(target) and d['arm']=='trial')
        work.append((cost,i))
    assert len(work)==len(sel)
    for cost,i in sorted(work,reverse=True):
        name=min(costs,key=costs.get);jobs[name].append(i);costs[name]+=cost
    return dict(input=frozen(),assign=jobs,estimated_nodes=costs,
                targets={str(i):{str(k):v for k,v in q.items()} for i,q in verdicts.items()})
def warm():
    sys.path.insert(0,str(TARGET))
    import agent,zengine,zboard,zsearch,zeval
    for module in (agent,zengine,zboard,zsearch,zeval):
        assert Path(module.__file__).resolve().parent==TARGET
    e=agent.ENGINE
    assert e.sinfo[zsearch.SI_GEN]==3 and not e.game_hashes
    assert agent.WEIGHTS==read(R/'modules.json')['files']['weights.npz']
    assert e.w1.shape==(6145,1024) and e.tt.nbytes==128*1024*1024
    return e
def observed(d):
    return {key:d[key] for key in ('move','depth','score_cp','nodes')}
def line(e,d,extra=False):
    import zengine as ze
    n=d['nodes']
    cap=3*n//256*256 if extra else n
    assert cap>=n
    e.replay_limit=(cap,d['depth'])
    soft,hard=ze.budget(int(d['before_ms']),500,d['ply'])
    u,s,depth=e.search(d['fen'],soft,hard)
    info=e.last_info
    sequence=[{k:r[k] for k in ('move','score_cp','nodes','depth')} for r in info['iterations']]
    desc=dict(move=u,depth=info['depth'],score_cp=info['score_cp'],nodes=info['stats']['nodes'])
    assert not info['fallback'] and not info['forced_move']==d['eligible']
    if d['eligible']:
        assert s==desc['score_cp'] and depth==desc['depth']==len(sequence)
    return dict(observed=desc,cap=cap,soft=soft,hard=hard,sequence=sequence,
        stop=bool(info['stats']['stop']),partial=info.get('partial_iteration_used',False),
        rescue=info.get('rescue_possible',False),generation=int(e.sinfo[ze.zs.SI_GEN]))
def replay(seed,g,plan):
    t={int(k):v for k,v in plan.items()}
    e=copy.deepcopy(seed)
    trials={};prefix=[];problem=None
    for d in g['timeline']:
        k=d['ply']
        if k>max(t):break
        if d['arm']!='trial' or d['tablebase']:continue
        assert d['before_ms']>=100
        if k in t:alt=copy.deepcopy(e)
        result=line(e,d)
        current=result['observed']
        ok=observed(d)==current and not result['rescue']
        prefix.append(dict(ply=k,ok=ok,**result))
        if not ok:
            problem=dict(ply=k,observed=observed(d),actual=current,rescue=result['rescue'])
            break
        if k in t:
            assert current['move']==t[k]['played'] and d['eligible']
            trial=line(alt,d,True)
            del alt
            ob=trial['observed'];seq=trial['sequence']
            assert seq[:len(result['sequence'])]==result['sequence'],(k,result,trial)
            assert trial['generation']==result['generation']
            assert ob['nodes']<=trial['cap'] and ob['nodes']>=d['nodes']
            assert chess.Board(d['fen']).parse_uci(ob['move'])
            trials[str(k)]=trial
        e.push_own_move(e.last_move)
    return dict(round=g['round'],prefix=prefix,problem=problem,trials=trials)
def resultfile(i):return OUT/f'{i:03}.json.gz'
def gradefile(i):return OUT/f'{i:03}.grades.gz'
def run_one(task,cpu):
    screen.config(cpu)
    job=read(R/'replay-lock.json');lock=sha(R/'replay-lock.json')
    assert job['input']==frozen()
    games=read(R/'games.json')
    batch=job['assign'][str(cpu)]
    if task=='replay':
        seed=warm()
        for i in batch:
            path=resultfile(i)
            if path.exists():
                existing=unpack(path)
                assert existing['round']==i and existing['lock']==lock and existing['cpu']==cpu
                continue
            print(now(),'start',i,flush=True)
            g=games[i-1]
            assert g['round']==i
            out=replay(seed,g,job['targets'][str(i)])
            pack(path,dict(out,lock=lock,cpu=cpu))
            print(now(),'replayed',i,len(out['trials']),out['problem'],flush=True)
    elif task=='grade':
        with screen.grader(cpu) as eng:
            for i in batch:
                rp=resultfile(i)
                path=gradefile(i)
                if path.exists():
                    assert unpack(path)['raw']==sha(rp) and unpack(path)['lock']==lock
                    continue
                results=unpack(rp)
                assert results['cpu']==cpu and results['lock']==lock
                need={}
                for k,t in results['trials'].items():
                    target=job['targets'][str(i)][k]
                    m=t['observed']['move']
                    if not t['rescue'] and m not in (target['played'],target['alt']):need[int(k)]=m
                grades={}
                if need:
                    for board,d in roots(games[i-1]):
                        if d['ply'] in need:
                            u=need.pop(d['ply'])
                            grades[str(d['ply'])]=dict(move=u,trace=query(eng,board,DEEP,u))
                assert not need
                pack(path,dict(round=i,lock=lock,cpu=cpu,raw=sha(rp),grades=grades))
        print(now(),'grade complete',cpu,flush=True)
    else:raise ValueError(task)
def dispatch(task,job):
    print(now(),task,flush=True)
    with contextlib.ExitStack() as stack:
        jobs=[]
        for cpu in CPUS:
            if all((resultfile(i) if task=='replay' else gradefile(i)).exists() for i in job['assign'][str(cpu)]):continue
            log=stack.enter_context((OUT/f'{task}-{cpu}.log').open('a',encoding='utf8'))
            jobs.append(subprocess.Popen([sys.executable,'-B','-u',str(R/'counterfactual.py'),task,str(cpu)],
                stdout=log,stderr=log,creationflags=subprocess.CREATE_NO_WINDOW))
        codes=[p.wait() for p in jobs]
    print(now(),task,codes,flush=True)
    if any(codes):raise RuntimeError('check replay lane logs')
def main():
    with exclusive():
        assert not (R/'replay-files.json').exists()
        OUT.mkdir(exist_ok=True)
        job=workspace()
        store(R/'replay-lock.json',job)
        print('Games',len(job['targets']),'estimated nodes',sum(job['estimated_nodes'].values()),flush=True)
        dispatch('replay',job)
        failures=sum(unpack(resultfile(int(i)))['problem'] is not None for i in job['targets'])
        print('Replay prefix mismatches',failures,flush=True)
        assert job['input']==frozen()
        dispatch('grade',job)
        assert job['input']==frozen()
        store(R/'replay-files.json',{p.name:sha(p) for p in sorted(OUT.glob('*.gz'))})
        print(now(),'done',sha(R/'replay-files.json'))
if __name__=='__main__':
    assert __debug__
    if len(sys.argv)==1:main()
    else:run_one(sys.argv[1],int(sys.argv[2]))

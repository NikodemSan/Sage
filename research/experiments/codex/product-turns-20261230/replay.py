"""Replay one history at a time. Each alternative starts with an independent copy of the actual prefix."""
from pathlib import Path
import contextlib,ctypes,gzip,json,msvcrt,os,subprocess,sys,time
sys.path.insert(0,str(Path(__file__).resolve().parent))
from inputs import R,TARGET,RAW,CPU,SF,JUDGE,WEIGHT,read,load,sha,lock,now,save
import chess,chess.engine
DEEP=3_000_000

def path(name,kind='replay'):return RAW/(name.replace('/','-')+'-'+kind+'.json.gz')
def pack(p,row):
    b=json.dumps(row,separators=(',',':'),sort_keys=True,allow_nan=False).encode()
    tmp=p.with_name(p.name+'.'+str(os.getpid())+'.tmp')
    with tmp.open('xb') as f:f.write(gzip.compress(b,mtime=0,compresslevel=2))
    assert load(tmp)==row and not p.exists()
    tmp.rename(p)

def pin(cpu):
    k=ctypes.WinDLL('kernel32',use_last_error=True)
    k.SetProcessAffinityMask.argtypes=(ctypes.c_void_p,ctypes.c_size_t)
    if not k.SetProcessAffinityMask(ctypes.c_void_p(-1),1<<cpu):
        raise ctypes.WinError(ctypes.get_last_error())

def warm():
    sys.path.insert(0,str(TARGET))
    import agent,zengine,zboard,zsearch,zeval,zpaired
    for module in (agent,zengine,zboard,zsearch,zeval,zpaired):
        assert Path(module.__file__).resolve().parent==TARGET
    e=agent.ENGINE
    assert e.sinfo[zsearch.SI_GEN]==3 and not e.game_hashes
    assert agent.WEIGHTS==WEIGHT and zpaired.AVX2 and e.mode==1
    assert e.w1.shape==(6145,1024) and e.w2.shape==(8224,) and e.tt.nbytes==128*1024*1024
    return e

def clone(src):
    import numpy as np,zengine
    # The engine's arrays are views into a single aligned work area. Preserve the views.
    e=zengine.Engine()
    e._work.view(np.uint8)[:]=src._work.view(np.uint8)
    assert np.shares_memory(e._work,e.tt) and not np.shares_memory(src._work,e.tt)
    e.w1,e.b1,e.w2,e.b2=src.w1,src.b1,src.w2,src.b2
    e.acc=src.acc.copy()
    e.mode,e.blend=src.mode,src.blend
    e.game_hashes=src.game_hashes.copy()
    e.last_move,e.last_fen=src.last_move,src.last_fen
    return e

def observed(d):return {key:d[key] for key in ('move','depth','score_cp','nodes')}
def line(e,d,cap):
    import zengine as ze
    assert cap>=d['nodes'] and not d['tablebase'] and d['before']>=100
    e.replay_limit=(cap,d['depth'])
    soft,hard=ze.budget(int(d['before']),500,d['ply'])
    u,s,depth=e.search(d['fen'],soft,hard)
    h=e.last_info
    seq=[[i['move'],i['score_cp'],i['nodes'],i.get('factor')] for i in h['iterations']]
    desc=dict(move=u,depth=h['depth'],score_cp=h['score_cp'],nodes=h['stats']['nodes'])
    assert not h['fallback'] and h['forced_move']==(d['depth']==0)
    if not h['forced_move']:assert s==desc['score_cp'] and depth==desc['depth']==len(seq)
    pv=ze.zs.find_pv(e.bd,e.st,e.undo,e.hs,e.tt,max_len=12)
    if not pv or pv[0]!=u:pv=[u]
    return dict(result=desc,cap=cap,soft=soft,hard=hard,seq=seq,pv=pv,stop=bool(h['stats']['stop']),
                partial=h.get('partial_iteration_used',False),rescue=h.get('rescue_possible',False),
                generation=int(e.sinfo[ze.zs.SI_GEN]))

def replay(seed,moves,job):
    e=clone(seed)
    targets={q['ply']:q for q in job['points']}
    rows=[]
    problem=None
    debt=0.
    previous=None
    import zengine as ze
    for d in moves:
        k=d['ply']
        if k>job['max']:break
        if not d['ours']:continue
        if d['tablebase']:
            previous=None
            continue
        spec=targets.get(k)
        if spec:before=clone(e)
        baseline=line(e,d,d['nodes'])
        same=baseline['result']==observed(d) and not baseline['rescue']
        row=dict(ply=k,same=same,original=baseline,alternatives={},donor=None)
        rows.append(row)
        if not same:
            problem=dict(ply=k,expected=observed(d),actual=baseline['result'],rescue=baseline['rescue'])
            break
        if spec:
            assert spec['move']==d['move'] and spec['n']==d['nodes']
            limits=sorted(set([spec['cap'],spec['triple']])-{0})
            for i,cap in enumerate(limits):
                branch=before if i==len(limits)-1 else clone(before)
                alt=line(branch,d,cap)
                del branch
                assert alt['seq'][:len(baseline['seq'])]==baseline['seq']
                assert alt['generation']==baseline['generation']
                assert d['nodes']<=alt['result']['nodes']<=cap
                assert chess.Board(d['fen']).parse_uci(alt['result']['move'])
                row['alternatives'][str(cap)]=alt
            del before
        # Static path approximation to turns that might lose an iteration to the funding cost.
        if job['all'] and d['depth']:
            ms=d['ms']
            clock=d['before']-debt
            soft,hard=ze.budget(int(clock),500,k)
            cost=ms*soft/baseline['soft']
            s=d['score_cp']
            boosted=(previous is not None and previous-s>=20 and abs(s)<=130 and abs(previous)<=200
                     and clock>=20000 and cost<min(.08*clock,.5*hard))
            assert bool(boosted)==bool(spec and 'funded' in spec['roles'])
            price=min(3.*cost,.15*clock,.9*hard) if boosted else cost
            row.update(boost=boosted,price=price,clock=clock,reduced=soft)
            if not boosted and not baseline['stop'] and soft<baseline['soft']:
                # A softer budget can cross a threshold one or more iterations earlier.
                # Reject any row whose own stop cannot be approximated by linear time in nodes.
                def stop(budget):
                    for j,(_,_,n,f) in enumerate(baseline['seq']):
                        if f is None or ms*n/d['nodes']>f*budget:return j+1
                    return None
                old=stop(baseline['soft'])
                new=stop(soft)
                row['modeled']=old==d['depth']
                if row['modeled'] and new is not None and new<old:
                    row['donor']=dict(depth=new,move=baseline['seq'][new-1][0])
            debt+=price-ms
        previous=d['score_cp']
        e.push_own_move(e.last_move)
    return dict(prefix=rows,problem=problem)
def query(eng,b,budget,u=None):
    trace=[]; maximum=0
    with eng.analysis(b,chess.engine.Limit(nodes=budget),game=object(),
                      root_moves=None if u is None else [b.parse_uci(u)]) as it:
        for x in it:
            maximum=max(maximum,int(x.get('nodes',0)))
            if not x.get('pv') or 'score' not in x or 'wdl' not in x or x.get('upperbound') or x.get('lowerbound'):
                continue
            pv=[m.uci() for m in x['pv'][:10]]
            score=x['score'].pov(b.turn)
            assert u is None or pv[0]==u
            trace.append(dict(cp=score.score(mate_score=10000),mate=score.mate(),
                        wdl=list(x['wdl'].pov(b.turn)),pv=pv,depth=x['depth'],nodes=x['nodes']))
    result=dict(max_nodes=maximum,trace=trace)
    if not trace or (maximum<budget and trace[-1]['mate'] is None and trace[-1]['depth']!=245):
        pack(RAW/f'early-{os.getpid()}-{time.time_ns()}.gz',dict(fen=b.fen(),u=u,budget=budget,trace=result))
        raise AssertionError((b.fen(),u,budget,maximum))
    return result

def need(row):
    if not row['same']:return set()
    u=row['original']['result']['move']
    picks={q['result']['move'] for q in row['alternatives'].values() if not q['rescue']}
    if row['donor']:picks.add(row['donor']['move'])
    return picks|{u} if picks-{u} else set()
def price(eng,moves,entry):
    lookup={r['ply']:need(r) for r in entry['prefix'] if need(r)}
    b=chess.Board(moves[0]['fen'])
    grades={}
    for m in moves:
        if not lookup:break
        assert b.fen()==m['fen']
        k=m['ply']
        if k in lookup:
            grades[str(k)]={u:query(eng,b,DEEP,u) for u in sorted(lookup.pop(k))}
        b.push_uci(m['move'])
    assert not lookup
    return grades

def run(cpu):
    pin(cpu)
    cfg=read(R/'lock.json')
    cache=R/'local'/(str(cpu)+'.gz')
    assert cfg['scripts']==lock() and cfg['cache'][str(cpu)]==sha(cache)
    assert all(sha(TARGET/n)==h for n,h in cfg['modules'].items()) and sha(SF)==JUDGE==cfg['sf']
    stamp=sha(R/'lock.json')
    games=load(cache)
    jobs={x['id']:x for x in read(R/'targets.json')['jobs']}
    order=cfg['assignments'][str(cpu)]
    assert set(order)==set(games)
    todo=[n for n in order if not path(n).exists()]
    if todo:seed=warm()
    for name in todo:
        print(now(),'start',name,flush=True)
        answer=replay(seed,games[name],jobs[name])
        pack(path(name),dict(cpu=cpu,id=name,lock=stamp,**answer))
        print(now(),name,len(answer['prefix']),answer['problem'],flush=True)
    if todo:del seed
    with chess.engine.SimpleEngine.popen_uci(str(SF),creationflags=subprocess.CREATE_NO_WINDOW|subprocess.BELOW_NORMAL_PRIORITY_CLASS) as eng:
        assert 'Stockfish 18' in eng.id['name']
        eng.configure({'Threads':1,'Hash':32,'UCI_ShowWDL':True})
        for name in order:
            before=load(path(name))
            assert before['lock']==stamp and before['cpu']==cpu and before['id']==name
            dest=path(name,'grade')
            source=sha(path(name))
            if not dest.exists():
                trace=price(eng,games[name],before)
                pack(dest,dict(cpu=cpu,id=name,lock=stamp,source=source,trace=trace))
                print(now(),'graded',name,len(trace),flush=True)
            out=load(dest)
            assert out['source']==source and out['lock']==stamp and out['id']==name
    print(now(),'done',cpu,flush=True)
def launch():
    cfg=read(R/'lock.json')
    assert cfg['scripts']==lock() and not (R/'hashes.json').exists()
    RAW.mkdir(exist_ok=True)
    with (R/'supervisor.lock').open('a+b') as f,contextlib.ExitStack() as stack:
        msvcrt.locking(f.fileno(),msvcrt.LK_NBLCK,1)
        children=[]
        for cpu in CPU:
            log=stack.enter_context((RAW/f'lane{cpu}.log').open('a',encoding='utf8'))
            env={k:v for k,v in os.environ.items() if not k.upper().startswith(('SAGE_','NUMBA_'))}
            env['SAGE_NUMBA_CACHE']='0'
            children.append(subprocess.Popen([sys.executable,'-B','-u',str(R/'replay.py'),str(cpu)],
                stdout=log,stderr=log,env=env,creationflags=subprocess.CREATE_NO_WINDOW|subprocess.BELOW_NORMAL_PRIORITY_CLASS))
        print(now(),'launched',len(children),'lanes',sum(cfg['nodes'].values()),flush=True)
        codes=[p.wait() for p in children]
        print(now(),'return codes',codes,flush=True)
        assert codes==[0]*len(CPU)
        files={p.name:sha(p) for p in sorted(RAW.glob('*.json.gz'))}
        assert len(files)==570 and cfg['scripts']==lock()
        save(R/'hashes.json',files)
        print(now(),'verified',sha(R/'hashes.json'),flush=True)
if __name__=='__main__':
    assert __debug__
    if len(sys.argv)==1:launch()
    else:run(int(sys.argv[1]))

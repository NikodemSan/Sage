"""Clean TT capacity screen. Run after the D18 pilot."""
from pathlib import Path
from prepare import R,read,write,sha
import os,sys,time,subprocess,ctypes as ct,statistics
from guard import snapshot
O=R/'equal'
P=O/'plan.json'
def freeze():
    O.mkdir(exist_ok=True)
    assert not list(O.iterdir())
    src=R.parent/'net4-pawn-key-v9-120p05'
    ev=src/'evidence'
    prev=read(R/'plan.json')
    files=read(ev/'plan.json')['files']['pin']
    gitfiles={}
    for f in prev['pin']:
        b=subprocess.check_output(['git','-C',str(R.parent.parent/'Sage'),'show',prev['source']+':sage_epyc/'+f])
        local=(src/'engines/pin'/f).read_bytes()
        assert (local.replace(b'\r\n',b'\n') if f.endswith('.py') else local)==b
        gitfiles[f]=b
    builds={}
    for size in [64,128,256,512]:
        a=O/str(size);a.mkdir()
        builds[str(size)]={}
        for f,h in files.items():
            if f=='provenance.json':continue
            b=(src/'engines/pin'/f).read_bytes()
            assert sha(src/'engines/pin'/f)==h
            b=gitfiles.get(f,b)
            if f=='zsearch.py':
                assert b.count(b'TT_BITS = 23')==1
                b=b.replace(b'TT_BITS = 23',b'TT_BITS = '+str(size.bit_length()+15).encode())
            p=a/f;p.parent.mkdir(exist_ok=True)
            p.write_bytes(b)
            builds[str(size)][f]=sha(p)
    cases=[]
    excluded={g['history'][0][0].split()[0] for g in prev['games']}
    for i,lane in enumerate(sorted(read(ev/'SUMMARY.json')['lanes'],key=lambda l:l['cpu'])):
        p=ev/('cpu'+str(lane['cpu']))/'match.jsonl'
        assert sha(p)==lane['hashes'][p.name]
        hist=[]
        for m in map(__import__('json').loads,p.read_bytes().splitlines()):
            if m['event']=='move':hist.append([m['request']['fen'],m['engine']=='pin',m['response']['move']])
            if m['event']=='game':
                if 'pin' in (m['white'],m['black']) and (m['white']=='pin')==(i%2==0) and len(hist)>=20 and hist[0][0].split()[0] not in excluded:
                    cases.append(dict(cpu=lane['cpu'],pair=m['pair'],digest=sha(p),history=hist[:20]))
                    excluded.add(hist[0][0].split()[0]);break
                hist=[]
    assert len(cases)==6
    seq=[[128,256,64,512],[256,512,128,64],[512,64,256,128],[64,128,512,256],[128,512,64,256],[256,64,512,128]]
    write(P,dict(source=prev['source'],files=builds,script=sha(Path(__file__)),protocol=sha(R/'EQUAL.md'),games=cases,
        arms=[row+row[::-1] for row in seq],budget_ms=2000,cpus=[0,2,4,6,8,10]))
def rss():
    buf=(ct.c_uint64*10)()
    assert ct.windll.psapi.GetProcessMemoryInfo(ct.c_void_p(-1),ct.byref(buf),80)
    return dict(peakWorkingMiB=buf[1]/1048576,peakCommitMiB=buf[9]/1048576)
def lane(i,phase):
    plan=read(P)
    assert sha(Path(__file__))==plan['script'] and sha(R/'EQUAL.md')==plan['protocol']
    cpu=plan['cpus'][i]
    assert ct.windll.kernel32.SetProcessAffinityMask(ct.c_void_p(-1),ct.c_size_t(1<<cpu))
    size=plan['arms'][i][phase] if phase>=0 else [128,256,512,64][i]
    d=O/str(size)
    for f,h in plan['files'][str(size)].items():assert sha(d/f)==h
    for k in list(os.environ):
        if k.upper().startswith('SAGE_'):del os.environ[k]
    os.environ.update(NUMBA_CACHE_DIR=str(d/'cache'),SAGE_NUMBA_CACHE='1')
    sys.path.insert(0,str(d))
    t=time.perf_counter()
    import agent, chess, numba, numpy
    sec=time.perf_counter()-t
    e=agent.ENGINE
    assert e.tt.nbytes==size*1048576
    data=dict(plan=sha(P),size=size,cpu=cpu,phase=phase,init=sec,versions=[sys.version,chess.__version__,numpy.__version__,numba.__version__])
    if phase<0:
        write(O/f'cold-{size}.json',dict(**data,**rss()))
        return
    g=plan['games'][i]
    def reset():
        e.new_game();e.sinfo[:]=0;e.last_move=0
    # Parity with instrumented TT at the first decision of this lane.
    v=read(R/'plan.json')['games'][i]
    turns=8 if phase<4 else 1
    seen=0
    for fen,own,u in v['history']:
        if own:
            e.search(fen,600000,600000,18,allow_rescue=False)
            ref=read(R/f'case-{i}-{size}.json')['rows'][seen]
            assert [{k:it[k] for k in ('nodes','move','depth','score_cp')} for it in e.last_info['iterations']]==ref['iterations']
            seen+=1
            if seen==turns:break
        else:e.set_position(fen)
    assert seen==turns
    data['verifiedTurns']=seen
    reset()
    b=chess.Board(g['history'][0][0])
    (O/f'ready-{phase}-{i}').touch()
    deadline=time.monotonic()+180
    while not (O/f'go-{phase}').exists():
        assert time.monotonic()<deadline
        time.sleep(.005)
    rows=[]
    for fen,own,u in g['history']:
        assert chess.Board(fen)==b
        if own:
            t=time.perf_counter();cpu0=time.process_time()
            move,score,depth=e.search(fen,20000,plan['budget_ms'],allow_rescue=False)
            ms=(time.perf_counter()-t)*1000
            info=e.last_info
            assert chess.Move.from_uci(move) in b.legal_moves and depth>0 and not info['fallback']
            rows.append(dict(fen=fen,move=move,score=score,depth=depth,elapsed=ms,cpu_ms=1000*(time.process_time()-cpu0),
                nodes=info['stats']['nodes'],stop=bool(info['stats']['stop']),partial=bool(info.get('partial_iteration_used')),iterations=info['iterations']))
        else:e.set_position(fen)
        b.push_uci(u)
    assert len(rows)==10
    write(O/f'result-{phase}-{i}.json',dict(**data,rows=rows,**rss()))
def run():
    if not P.exists():freeze()
    for phase in range(-1,8):
        n=4 if phase<0 else 6
        assert snapshot()[2]>4800
        print(time.strftime('%T') if os.name!='nt' else time.strftime('%H:%M:%S'),'phase',phase,flush=True)
        procs=[subprocess.Popen([sys.executable,'-B',__file__,str(i),str(phase)]) for i in range(n)]
        if phase>=0:
            deadline=time.monotonic()+180
            while not all((O/f'ready-{phase}-{i}').exists() for i in range(n)):
                assert all(p.poll() is None for p in procs) and time.monotonic()<deadline
                time.sleep(.1)
            (O/f'go-{phase}').touch()
        assert [p.wait() for p in procs]==[0]*n
    print('complete',flush=True)
if __name__=='__main__':
    if len(sys.argv)>1:lane(int(sys.argv[1]),int(sys.argv[2]))
    else:run()


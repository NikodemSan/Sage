from pathlib import Path
import sys,datetime,ctypes,time,os,json,subprocess,hashlib,concurrent.futures as cf
import chess
cpus=list(range(0,12,2))
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
src=Path('../net4-scale812-match')
root=Path('engine')
def freeze():
    import importlib.metadata as md,shutil
    old=json.load(open(src/'evidence/plan.json'))
    assert sha(src/'evidence/plan.json')=='b2ae4b30d9d07b2f5547bb0d1d18717d8c2ad7b986a01de55ae7a637649f1e90'
    root.mkdir(exist_ok=True)
    for name,h in old['files']['scale812'].items():
        if not (name.endswith('.py') or name=='weights.npz'):continue
        f=src/'engines'/'scale812'/name
        assert sha(f)==h
        shutil.copyfile(f,root/name)
    assert sha(root/'weights.npz')=='9e1c1eb0c2ecd174b3b38571e4be5d815ce6d707798af309b3e3913533beedc4'
    assert sha('starts.json')=='b2206a277029c437b4c0110142814d3900e5b36ac385455cc7a48109b92c44e0'
    assert not any(k.startswith('SAGE_') for k in os.environ)
    files=[*root.glob('*.py'),root/'weights.npz',*map(Path,['starts.json','DESIGN.md','sample.py','run.py'])]
    plan=dict(source=old['source'],utc=str(datetime.datetime.now(datetime.UTC)),files={f.as_posix():sha(f) for f in files},python=sys.version,versions={k:md.version(k) for k in ('chess','numba','numpy','llvmlite')})
    with open('plan.json','x') as f:json.dump(plan,f,indent=1)
    print(sha('plan.json'),flush=True)
def worker(cpu):
    assert ctypes.WinDLL('kernel32').SetProcessAffinityMask(ctypes.c_void_p(-1),ctypes.c_size_t(1<<cpu))
    for key in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMBA_NUM_THREADS'):os.environ[key]='1'
    os.environ['NUMBA_CACHE_DIR']=str(Path('cache',str(cpu)).resolve())
    for file,h in json.load(open('plan.json'))['files'].items():assert sha(file)==h
    sys.path.insert(0,str(root.resolve()))
    import zengine as ze,zsearch as zs,zboard as zb
    players=[ze.Engine(str(root/'weights.npz')) for _ in range(3)]
    fresh=players[-1]
    for e in players:
        e.search(chess.STARTING_FEN,30000,30000,max_depth=5,allow_rescue=False)
        zs.find_pv(e.bd,e.st,e.undo,e.hs,e.tt)
        e.push_own_move(e.last_move)
    def think(e,fen,copy=None):
        t=time.perf_counter()
        if copy is not None:
            e.new_game()
            e.game_hashes=list(copy[0])
            e.sinfo[:]=0
            e.sinfo[zs.SI_GEN]=copy[1]
        reset=(time.perf_counter()-t)*1000
        assert reset<1500
        u,s,d=e.search(fen,60000,1500-reset,allow_rescue=False)
        ms=(time.perf_counter()-t)*1000
        info=e.last_info
        pv=zs.find_pv(e.bd,e.st,e.undo,e.hs,e.tt,max_len=10)
        if not pv or pv[0]!=u:pv=[u]
        return dict(u=u,s=s,d=d,ms=ms,reset=reset,pv=pv,**{'info':info})
    with open(f'lane{cpu}.jsonl','x') as f:
        def emit(**kw):print(json.dumps(kw),file=f,flush=True)
        emit(type='ready',cpu=cpu,plan=sha('plan.json'),utc=str(datetime.datetime.now(datetime.UTC)))
        for g in json.load(open('starts.json'))[cpu//2::6]:
            for e in players:e.new_game();e.sinfo[:]=0
            b=chess.Board(g['fen']);predict=[None,None];stack=[]
            for p in range(16,64):
                if b.is_game_over() or b.is_repetition(3) or b.is_fifty_moves():break
                fen=b.fen();side=p%2;e=players[side]
                order=g['schedule'].get(str(p),'W')
                copy=(e.game_hashes.copy(),int(e.sinfo[zs.SI_GEN]))
                expected=predict[side];predicted=bool(stack and stack[-1]==expected)
                if len(order)>1:
                    fresh.set_position(fen)
                    key=int(fresh.hs[int(fresh.st[zb.ST_HISTLEN])]);idx=key&zs.TT_MASK
                    ttdepth=(int(e.tt[2*idx+1])>>37)&255 if zs.tt_match(e.tt,idx,key) else -1
                else:ttdepth=None
                results={}
                for tag in order:
                    q=think(e,fen) if tag=='W' else think(fresh,fen,copy)
                    assert b.parse_uci(q['u']) and not q['info']['fallback']
                    results[tag]=q
                if 'F' in results:assert fresh.game_hashes==e.game_hashes
                w=results['W'];pv=w['pv']
                predict[side]=pv[1] if len(pv)>1 else None
                e.push_own_move(e.last_move)
                b.push_uci(w['u']);stack.append(w['u'])
                emit(type='move',id=g['id'],p=p,fen=fen,order=order,ttdepth=ttdepth,expected=expected,predicted=predicted,results=results)
            emit(type='end',id=g['id'],plies=len(stack),end=b.fen(),utc=str(datetime.datetime.now(datetime.UTC)))
        emit(type='done',cpu=cpu)
if __name__=='__main__':
    if len(sys.argv)>1:worker(int(sys.argv[1]))
    else:
        freeze()
        with cf.ThreadPoolExecutor(6) as pool:list(pool.map(lambda cpu:subprocess.run([sys.executable,'-B',__file__,str(cpu)],check=True),cpus))

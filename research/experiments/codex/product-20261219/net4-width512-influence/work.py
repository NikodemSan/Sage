import os,sys,subprocess,ctypes,random,json,time,hashlib
from pathlib import Path
R=Path(__file__).resolve().parent
roots=json.loads((R/'roots.json').read_bytes())
def read(tag):
    return sorted([json.loads(l) for f in R.glob(tag+'-*.jsonl') for l in f.read_text().splitlines()],key=lambda a:a['i'])
def many(tag,n):
    t=time.monotonic()
    ps=[subprocess.Popen([sys.executable,'-B',__file__,tag,str(k),str(n)],creationflags=subprocess.CREATE_NO_WINDOW) for k in range(n)]
    code=[p.wait() for p in ps]
    print(tag,code,int(time.monotonic()-t),flush=True)
    assert not any(code)
def worker(tag,k,n):
    os.environ.update(SAGE_NUMBA_CACHE='0',NUMBA_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1')
    assert ctypes.windll.kernel32.SetProcessAffinityMask(ctypes.c_void_p(-1),1<<(2*k))
    import chess,chess.engine
    if tag in ('sf','grade'):
        sf=R.parent/'net4-search-scaling-inputs/stockfish/stockfish-windows-x86-64-avx2.exe'
        assert hashlib.sha256(sf.read_bytes()).hexdigest()=='c86215fa1977d53b82ed854540a4c7b025be4cd042276c85ba3de53fb9118911'
        if tag=='sf':
            fs=[a['fen'] for r in read('run') for a in r['events']]
        else:
            fs=[]
            for r in read('run'):
                for m in sorted({a['after']['ret'][0] for a in r['events']}|{r['ref']['ret'][0]}):
                    b=chess.Board(roots[r['i']]['fen'])
                    b.push_uci(m)
                    fs.append(b.fen())
        with chess.engine.SimpleEngine.popen_uci(str(sf),creationflags=subprocess.CREATE_NO_WINDOW) as eng,(R/f'{tag}-{k}.jsonl').open('x') as out:
            assert 'Stockfish 18' in eng.id['name']
            eng.configure({'Threads':1,'Hash':32})
            for i in range(k,len(fs),n):
                b=chess.Board(fs[i])
                row=dict(i=i,fen=fs[i])
                for cap in ([30000,120000] if tag=='sf' else [120000,500000]):
                    info=eng.analyse(b,chess.engine.Limit(nodes=cap),game=object())
                    s=info['score'].relative
                    assert info['nodes']>=cap or s.is_mate() or b.is_game_over()
                    row[cap]=dict(cp=s.score(mate_score=30000),mate=s.mate(),depth=info['depth'],nodes=info['nodes'],pv=[m.uci() for m in info.get('pv',[])])
                print(json.dumps(row),file=out,flush=True)
        return
    sys.path.insert(0,str(R/('control' if tag=='base' else 'engine')))
    import numpy as np,zengine as z,zboard as zb
    e=z.Engine(str(R/'engine/weights.npz'))
    assert e.tt.nbytes==128*1024*1024
    def search(event):
        for name in ('tt','mvbuf','scbuf','killers','history','cont','caphist','counter','ss','sbuf','corr','sinfo','tinfo','acc'):
            getattr(e,name).fill(0)
        e.bd,e.st,e.undo,e.hs=zb.new_state()
        e.game_hashes=history.copy()
        e.last_info={};e.last_fen='';e.last_move=0;e.abort=False
        e.event=event
        ret=e.search(root['fen'],1000000,1000000,max_depth=64,allow_rescue=False)
        info=e.last_info
        it=[{a:b for a,b in row.items() if a!='ms'} for row in info['iterations']]
        assert info['stats']['nodes']==163840 or abs(ret[1])>=20000
        if event[0]>0:assert e.sinfo[23]==1
        return dict(ret=list(ret),it=it,stats=info['stats'],partial=bool(info['partial_iteration_used']))
    with (R/f'{tag}-{k}.jsonl').open('x') as out:
        for root in roots[k::n]:
            i=root['i']
            e.game_hashes=[]
            b=chess.Board()
            for u in root['moves']:
                e.set_position(b.fen())
                b.push_uci(u)
            assert root['fen']==b.fen()
            history=e.game_hashes.copy()
            ref=search([-1,0,0,0,0,0,0])
            events=[]
            if tag=='run':
                size=int(e.sinfo[12])
                assert 0<=size<=20000
                rows=e.sinfo[512:].reshape(-1,44)[:size].copy()
                rng=random.Random(171227+i)
                used=set()
                for cut in [True,False]:
                    opts=[v.tolist() for v in rows if bool(v[2]>=v[3])==cut]
                    rng.shuffle(opts)
                    for group in ['carried','random']:
                        ct=0
                        for v in (sorted(opts,key=lambda v:-v[6]) if group=='carried' else opts):
                            node,key,stand,beta,ply,raw,carry=v[:7]
                            if key in used:continue
                            path=[zb.move_to_uci(m) for m in v[12:12+ply]]
                            p=b.copy(stack=False)
                            for m in path:p.push_uci(m)
                            assert p.is_valid() and not p.is_check()
                            used.add(key)
                            arg=v[:6]+[2*beta-1-stand]
                            events.append(dict(arg=arg,group=group,carry=carry,cut=cut,path=path,fen=p.fen()))
                            ct+=1
                            if ct==4:break
                for a in events:
                    a['after']=search(a['arg'])
            print(json.dumps(dict(i=i,ref=ref,events=events)),file=out,flush=True)
def verify():
    base,run=read('base'),read('run')
    assert len(base)==len(run)==72
    for i,(a,b) in enumerate(zip(base,run)):
        assert a['i']==b['i']==i and a['ref']==b['ref'],i
    print('verified',len(base),sum(len(b['events']) for b in run),flush=True)
if __name__=='__main__':
    if len(sys.argv)>1:worker(sys.argv[1],int(sys.argv[2]),int(sys.argv[3]))
    else:
        many('run',6)
        many('base',3)
        verify()
        many('sf',6)
        many('grade',6)

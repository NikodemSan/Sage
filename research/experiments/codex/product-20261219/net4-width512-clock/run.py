import os,sys,subprocess,ctypes,random,json,time,hashlib,traceback
from pathlib import Path
R=Path(__file__).resolve().parent
samples=json.loads((R/'sample.json').read_bytes())
def read(tag):
    return sorted([json.loads(l) for f in R.glob(tag+'-*.jsonl') for l in f.read_text().splitlines()],key=lambda a:a['i'])
def many(tag):
    t=time.monotonic()
    ps=[subprocess.Popen([sys.executable,'-B',__file__,tag,str(k)],creationflags=subprocess.CREATE_NO_WINDOW) for k in range(6)]
    code=[p.wait() for p in ps]
    print(tag,code,int(time.monotonic()-t),flush=True)
    assert not any(code)
def worker(tag,k):
    os.environ.update(SAGE_NUMBA_CACHE='0',NUMBA_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1')
    assert ctypes.windll.kernel32.SetProcessAffinityMask(ctypes.c_void_p(-1),1<<(2*k))
    import chess,chess.engine
    if tag=='grade':
        sf=R.parent/'net4-search-scaling-inputs/stockfish/stockfish-windows-x86-64-avx2.exe'
        assert hashlib.sha256(sf.read_bytes()).hexdigest()=='c86215fa1977d53b82ed854540a4c7b025be4cd042276c85ba3de53fb9118911'
        fs=[]
        run=read('run')
        assert len(run)==len(samples)
        for r in run:
            opts=sorted(set(t['move'] for t in r['choice']))
            if len(opts)<2:continue
            for m in opts:
                b=chess.Board(samples[r['i']]['fen'])
                b.push_uci(m)
                fs.append(b.fen())
        fs=sorted(set(fs))
        with chess.engine.SimpleEngine.popen_uci(str(sf),creationflags=subprocess.CREATE_NO_WINDOW) as eng,(R/f'{tag}-{k}.jsonl').open('x') as out:
            assert 'Stockfish 18' in eng.id['name']
            eng.configure({'Threads':1,'Hash':32})
            for i in range(k,len(fs),6):
                b=chess.Board(fs[i])
                row=dict(i=i,fen=fs[i])
                for cap in [120000,500000]:
                    info=eng.analyse(b,chess.engine.Limit(nodes=cap),game=object())
                    s=info['score'].relative
                    assert info['nodes']>=cap or s.is_mate() or b.is_game_over()
                    row[cap]=dict(cp=s.score(mate_score=30000),mate=s.mate(),depth=info.get('depth'),nodes=info['nodes'],pv=[m.uci() for m in info.get('pv',[])])
                print(json.dumps(row),file=out,flush=True)
        return
    sys.path.insert(0,str(R/'engine'))
    import numpy as np,zengine as z,zboard as zb
    e=z.Engine(str(R/'engine/weights.npz'))
    assert e.tt.nbytes==128*1024*1024
    order=samples.copy()
    random.Random(171229).shuffle(order)
    with (R/f'run-{k}.jsonl').open('x') as out:
        for root in order[k::6]:
            for name in ('tt','mvbuf','scbuf','killers','history','cont','caphist','counter','ss','sbuf','corr','sinfo','tinfo','acc'):
                getattr(e,name).fill(0)
            e.bd,e.st,e.undo,e.hs=zb.new_state()
            e.game_hashes=[]
            e.last_info={};e.last_fen='';e.last_move=0;e.abort=False
            for f in root['history']:e.set_position(f)
            e.virtual=[(s*rate,h*rate) for (s,h),rate in [(root['A'],795.384),(root['F'],795.384),(root['A'],795.384*1.35)]]
            ret=e.search(root['fen'],1000000,1000000,max_depth=64,allow_rescue=False)
            info=e.last_info
            it=[{a:b for a,b in row.items() if a!='ms'} for row in info['iterations']]
            assert it and not info['stats']['stop']
            choice=[]
            for soft,hard in e.virtual:
                for j,row in enumerate(it):
                    if row['nodes']>hard:
                        assert j>0
                        choice.append(dict(reason='hard',**it[j-1]))
                        break
                    if 'factor' not in row:
                        assert abs(row['score_cp'])>20000
                        choice.append(dict(reason='mate',**row))
                        break
                    if row['nodes']>soft*row['factor']:
                        choice.append(dict(reason='soft',**row))
                        break
            assert len(choice)==3
            print(json.dumps(dict(i=root['i'],it=it,choice=choice,ret=ret,limits=e.virtual)),file=out,flush=True)
if __name__=='__main__':
    if len(sys.argv)>1:
        try:worker(sys.argv[1],int(sys.argv[2]))
        except BaseException:
            (R/f'failure-{sys.argv[1]}-{sys.argv[2]}.log').write_text(traceback.format_exc())
            raise
    else:
        many('run')
        many('grade')

from cases import *
import sys
def instrument():
    root=Path('probe')
    root.mkdir(exist_ok=True)
    for src in Path('../engines/control').glob('*.py'):
        if src.name=='agent.py':continue
        assert src.read_bytes()==(Path('../engines/scale812')/src.name).read_bytes()
        code=src.read_text(encoding='utf8')
        if src.name=='zsearch.py':
            line='    sinfo[SI_NODES] += 1'
            assert code.count(line)==2
            code=code.replace(line,line+'\n    if tinfo[1] > 0 and sinfo[SI_NODES] >= tinfo[1]:\n        sinfo[SI_STOP] = 1')
        (root/src.name).write_text(code,encoding='utf8')
def engine(cpu):
    for key in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMBA_NUM_THREADS'):os.environ[key]='1'
    assert ctypes.WinDLL('kernel32').SetProcessAffinityMask(ctypes.c_void_p(-1),ctypes.c_size_t(1<<cpu))
    sys.path.insert(0,str(Path('probe').resolve()))
    import zengine
    return zengine.Engine()
def search(e,fen,cap,depth=64):
    e.tinfo[1]=cap
    u,s,d=e.search(fen,600000,900000,max_depth=depth,allow_rescue=False)
    assert e.sinfo[0]<=cap
    return dict(u=u,s=s,d=d,n=int(e.sinfo[0]),partial=e.last_info.get('partial_iteration_used'),it=e.last_info['iterations'])
def job(cpu):
    e=engine(cpu)
    import zeval as ze
    with open(f'cold{cpu}.jsonl','x') as f:
        for c in json.load(open('targets.json'))[cpu//2::6]:
            for arm in ['control','scale812']:
                e.load_nnue(f'../engines/{arm}/weights.npz')
                for mult in (1,3):
                    e.new_game()
                    e.sinfo[:]=0
                    b=chess.Board(c['start'])
                    for move in c['moves']:
                        e.set_position(b.fen())
                        b.push_uci(move)
                    e.set_position(b.fen())
                    static=int(ze.evaluate(e.bd,e.st,e.mode,e.tbl_mg,e.tbl_eg,e.acc,0,e.w1,e.w2,e.b2))
                    r=search(e,b.fen(),mult*c['n'])
                    print(json.dumps(dict(id=c['id'],p=c['p'],arm=arm,m=mult,static=static,**r)),file=f,flush=True)
def launch(script):
    instrument()
    with cf.ThreadPoolExecutor(6) as pool:list(pool.map(lambda cpu:subprocess.run([sys.executable,'-B',script,str(cpu)],check=True),cpus))
if __name__=='__main__':
    if len(sys.argv)>1:job(int(sys.argv[1]))
    else:launch(__file__)


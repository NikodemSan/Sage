import chess,chess.engine,subprocess,ctypes,os,json,hashlib,concurrent.futures as cf
from pathlib import Path
cpus=range(0,12,2)
sf=Path(os.environ.get('SF18','../../net4-search-scaling-inputs/stockfish/stockfish-windows-x86-64-avx2.exe')).resolve()
def setup(cpu):
    assert hashlib.sha256(sf.read_bytes()).hexdigest()=='c86215fa1977d53b82ed854540a4c7b025be4cd042276c85ba3de53fb9118911'
    e=chess.engine.SimpleEngine.popen_uci(str(sf),creationflags=subprocess.CREATE_NO_WINDOW)
    k=ctypes.WinDLL('kernel32')
    k.OpenProcess.restype=ctypes.c_void_p
    h=ctypes.c_void_p(k.OpenProcess(0x200,False,e.transport.get_pid()))
    assert k.SetProcessAffinityMask(h,ctypes.c_size_t(1<<cpu))
    k.CloseHandle(h)
    e.configure({'Threads':1,'Hash':32})
    return e
def probe(e,b,n,move=None,depth=None):
    out=[]
    with e.analysis(b,chess.engine.Limit(nodes=n,depth=depth),game=object(),root_moves=[b.parse_uci(move)] if move else None) as stream:
        for i in stream:
            if i.get('pv') and 'score' in i and not (i.get('upperbound') or i.get('lowerbound')):
                out.append(dict(cp=i['score'].white().score(mate_score=10000),pv=[m.uci() for m in i['pv'][:10]],d=i['depth'],nodes=i['nodes']))
    return out
def games(cpu):
    rows=[]
    for l in Path(f'../evidence/cpu{cpu}/match.jsonl').open():
        r=json.loads(l)
        if r['event']=='move': rows.append(r)
        if r['event']=='game':
            assert len(rows)==r['played']
            yield r,rows
            rows=[]
    assert not rows
def run(cpu):
    e=setup(cpu)
    try:
        with open(f'scout{cpu}.jsonl','x') as f:
            for g,rows in games(cpu):
                b=chess.Board(g['fen'])
                for r in rows:
                    assert b.fen()==chess.Board(r['request']['fen']).fen()
                    s=probe(e,b,16000)
                    print(json.dumps(dict(id=g['pair'],p=r['ply'],men=len(b.piece_map()),**s[-1])),file=f)
                    b.push_uci(r['response']['move'])
                f.flush()
    finally: e.quit()
if __name__=='__main__':
    with cf.ThreadPoolExecutor(6) as pool: list(pool.map(run,cpus))

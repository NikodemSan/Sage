import sys,ctypes,subprocess,json,hashlib,time
from pathlib import Path
import chess,chess.engine
R=Path(__file__).resolve().parent
sf=R.parent/'net4-search-scaling-inputs/stockfish/stockfish-windows-x86-64-avx2.exe'
def fens():
    rows=json.loads((R/'trace.json').read_bytes())
    return [r['root']['fen'] for r in rows]+[c['fen'] for r in rows for p in r['pairs'] for c in p['children']]
def lane(k):
    assert ctypes.windll.kernel32.SetProcessAffinityMask(ctypes.c_void_p(-1),1<<(k*2))
    fs=fens()
    with chess.engine.SimpleEngine.popen_uci(str(sf),creationflags=subprocess.CREATE_NO_WINDOW) as e:
        assert 'Stockfish 18' in e.id['name'],e.id
        e.configure({'Threads':1,'Hash':32})
        for n in [30000,120000]:
            with (R/f'sf{n}-{k}.jsonl').open('x') as out:
                for i in range(k,len(fs),6):
                    b=chess.Board(fs[i])
                    info=e.analyse(b,chess.engine.Limit(nodes=n),game=object())
                    s=info['score'].relative
                    assert info['nodes']>=n or s.is_mate() or b.is_game_over()
                    print(json.dumps(dict(i=i,fen=fs[i],cp=s.score(mate_score=30000),mate=s.mate(),depth=info['depth'],nodes=info['nodes'],pv=[m.uci() for m in info.get('pv',[])])),file=out,flush=True)
if __name__=='__main__':
    if len(sys.argv)>1:lane(int(sys.argv[1]))
    else:
        t=time.monotonic()
        assert hashlib.sha256(sf.read_bytes()).hexdigest()=='c86215fa1977d53b82ed854540a4c7b025be4cd042276c85ba3de53fb9118911'
        procs=[subprocess.Popen([sys.executable,'-B',__file__,str(k)],creationflags=subprocess.CREATE_NO_WINDOW) for k in range(6)]
        status=[p.wait() for p in procs]
        assert not any(status),status
        print(len(fens()),time.monotonic()-t)

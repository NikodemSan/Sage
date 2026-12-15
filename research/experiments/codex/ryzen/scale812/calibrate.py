"""Check side, piece indexing and score scale against independent local Stockfish labels."""
import numpy as np,chess,chess.engine,subprocess,hashlib,json,concurrent.futures
from pathlib import Path
R=Path(__file__).resolve().parent
sf=R.parent/'net4-search-scaling-inputs/stockfish/stockfish-windows-x86-64-avx2.exe'
digest=hashlib.sha256(sf.read_bytes()).hexdigest()
assert digest=='c86215fa1977d53b82ed854540a4c7b025be4cd042276c85ba3de53fb9118911'
dt=np.dtype([('key','<u8'),('pcs','<u2',32),('score','<i2'),('ply','<u2'),('kings','u1',2),('stm','u1'),('result','i1')])
def probe(i):
    data=np.fromfile(f'sample{i}.bin',dtype=dt)
    rows=[]
    with chess.engine.SimpleEngine.popen_uci(str(sf),creationflags=subprocess.CREATE_NO_WINDOW) as fish:
        fish.configure({'Threads':1,'Hash':16})
        for line in Path(f'probe{i}.tsv').read_text().splitlines():
            index,fen,move,score,result=line.split('\t')
            b=chess.Board(fen)
            r=data[int(index)]
            m=b.parse_uci(move)
            assert b.is_valid() and not b.is_check() and not b.is_capture(m) and not m.promotion
            assert [b.king(True),b.king(False)]==r['kings'].tolist() and int(not b.turn)==r['stm']
            pcs=sorted((p.piece_type-1+6*int(not p.color))*64+sq for sq,p in b.piece_map().items())
            assert pcs==sorted(int(x) for x in r['pcs'] if x<768)
            assert r['score']==int(score) and r['result']==int(result)
            info=fish.analyse(b,chess.engine.Limit(nodes=10000),game=index)
            cp=info['score'].relative.score()
            rows.append(dict(fen=fen,raw=int(score),result=int(result),cp=cp,depth=info['depth'],nodes=info['nodes'],move=move))
    Path(f'labels{i}.json').write_text(json.dumps(rows))
    a=np.array([[x['raw'],x['cp']] for x in rows if x['cp'] is not None and 50<=abs(x['raw'])<=800 and abs(x['cp'])<1200])
    return dict(probes=len(rows),midrange=len(a),median_ratio=float(np.median(a[:,1]/a[:,0])),sign=float(np.mean(a[:,1]*a[:,0]>0)),corr=float(np.corrcoef(a.T)[0,1]),result_corr=float(np.corrcoef(data['score'],data['result'])[0,1]))
if __name__=='__main__':
    with concurrent.futures.ThreadPoolExecutor(4) as pool:s=list(pool.map(probe,range(4)))
    print(s)
    Path('scale.json').write_text(json.dumps(dict(stockfish=digest,checks=s),indent=2))

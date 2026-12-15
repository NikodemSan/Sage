"""Source-wide spot checks and retained distributions. No model access."""
import chess, chess.engine, subprocess
from calibrate import sf,digest
from audit import wait,sha
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np,json,collections
def examine(i):
    result=[]
    with chess.engine.SimpleEngine.popen_uci(str(sf),creationflags=subprocess.CREATE_NO_WINDOW) as e:
        e.configure({'Threads':1,'Hash':16})
        for k in range(0,96,4):
            name=f'{i}-{k:02}'
            m=wait(Path('data')/(name+'.json'))
            samples=(Path('data')/(name+'.tsv')).read_text().splitlines()
            for j,line in enumerate(samples):
                index,fen,move,score,outcome=line.split('\t')
                b=chess.Board(fen)
                mv=b.parse_uci(move)
                assert b.is_valid() and not b.is_check() and not b.is_capture(mv) and not mv.promotion
                if j%3 or int(index)>=m['count']:continue
                z=e.analyse(b,chess.engine.Limit(nodes=10000),game=(k,j))
                result.append(dict(name=name,fen=fen,raw=int(score),result=int(outcome),cp=z['score'].relative.score(),
                                   nodes=z['nodes'],depth=z['depth']))
    return result
if __name__=='__main__':
    with ThreadPoolExecutor(3) as pool:samples=list(pool.map(examine,range(3)))
    Path('checks-wide.json').write_text(json.dumps(samples))
    m=wait(Path('data/manifest.json'))
    report={}
    for i,s in enumerate(samples):
        keep=[x for x in s if x['cp'] is not None and 50<=abs(x['raw'])<=800 and abs(x['cp'])<=1200]
        x,y=np.array([(r['raw'],r['cp']) for r in keep]).T
        shards=[r for r in m['train'] if r['file'].startswith(str(i)+'-')]
        report[i]=dict(teacher=digest,probes=len(s),kept=len(keep),sign=float(np.mean(x*y>0)),corr=float(np.corrcoef(x,y)[0,1]),
                       median_cp_per_unit=float(np.median(y/x)),median_abs_err_cp=float(np.median(abs(.32*x-y))),
                       positions=sum(r['count'] for r in shards),ldw=np.sum([r['result_ldw'] for r in shards],axis=0).tolist(),
                       material_counts=np.sum([r['piece_counts'] for r in shards],axis=0).tolist())
    print(report)
    Path('coverage.json').write_text(json.dumps(report,indent=2))

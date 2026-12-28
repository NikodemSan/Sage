"""Independent PGN header and WDL check. Legality and clocks are checked by recount.py."""
from pathlib import Path
from collections import Counter,defaultdict
import os
os.environ['OPENBLAS_NUM_THREADS']='1'
import math, json, sys
import chess.pgn
import numpy as np

R=Path(__file__).resolve().parent

def run(label):
    assert __debug__ and label in ('first','both','match')
    n,clock=(600,'10+0.1') if label=='both' else (360,'120+0.5')
    logs=[R/'first',R/'second'] if label=='both' else [R/'match']
    if label=='first': n,clock,logs=300,'10+0.1',[R/'first']
    scores={}
    pairs=defaultdict(list)
    for p in logs:
        files=sorted((p/'evidence').glob('cpu*/match.pgn'))
        assert len(files)==6
        for f in files:
            with f.open(encoding='utf8') as fd:
                while (h:=chess.pgn.read_headers(fd)) is not None:
                    assert h['TimeControl']==clock and {h['White'],h['Black']}=={'control','trial'}
                    i=int(h['Round'])
                    assert i not in scores
                    x={'1-0':2,'1/2-1/2':1,'0-1':0}[h['Result']]
                    scores[i]=x if h['White']=='trial' else 2-x
                    key=tuple(h['FEN'].split()[:4])
                    pairs[key].append((i,h['White'],f.parent.name,scores[i]))
    assert set(scores)==set(range(1,n+1)) and len(pairs)==n//2
    results=Counter(scores.values())
    totals=[]
    for a,b in pairs.values():
        assert a[0]%2==1 and b[0]==a[0]+1 and a[1]!=b[1] and a[2]==b[2]
        totals.append(a[3]+b[3])
    hist=[totals.count(i) for i in range(5)]
    k=len(totals)
    rate=sum(totals)/(4*k)
    elo=400*math.log10(rate/(1-rate))
    # Independent approximation to the published exact pair bootstrap.
    draws=np.random.default_rng(26122604).multinomial(k,np.array(hist)/k,size=100000)
    bounds=np.quantile((draws @ np.arange(5,dtype=np.int64))/(4*k),[.025,.975])
    final=json.loads((R/(label+'-result.json')).read_bytes())
    assert final['wdl']['all']==[results[i] for i in [2,1,0]]
    assert hist==final['pentanomial'] and abs(elo-final['elo'])<1e-10 and rate==final['score']
    assert max(abs(bounds-final['paired_95']))<=2/(4*k)
    print('PGN checks passed',n, final['wdl']['all'],hist,rate,elo,bounds.tolist())

if __name__=='__main__':
    run(*sys.argv[1:])

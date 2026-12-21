"""Reconcile both PGN sets against every engine request, move and final result."""
import chess,chess.pgn
from pathlib import Path
import json,gzip
from collections import Counter,defaultdict
ROOT=Path(__file__).resolve().parent
def gamefiles(d):
    a=defaultdict(list)
    score=Counter()
    nodes=calls=0
    for cpu in range(0,12,2):
        folder=d/'evidence'/('cpu'+str(cpu))
        p=folder/'match.jsonl'
        q=folder/'match.pgn'
        with (p.open('rb') if p.exists() else gzip.open(str(p)+'.gz','rb')) as raw, q.open(encoding='utf8') as pg:
            hist=[]
            for ln in raw:
                k=json.loads(ln)
                if k['event']=='move':hist.append(k)
                elif k['event']=='game':
                    g=chess.pgn.read_game(pg)
                    assert not g.errors and g.headers['TimeControl']=='10+0.1'
                    assert all(g.headers[t]==k[t.lower()] for t in ['FEN','White','Black','Result','Termination'])
                    b=g.board()
                    assert len(hist)==k['played']
                    for m,x in zip(g.mainline_moves(),hist,strict=True):
                        assert x['failure']==None and not x['response']['fallback']
                        assert m.uci()==x['response']['move'] and m in b.legal_moves
                        assert b.fen()==chess.Board(x['request']['fen']).fen() and b.ply()==x['ply']
                        assert x['engine']==k['white' if b.turn else 'black'] and x['pair']==k['pair']
                        b.push(m);calls+=1;nodes+=x['response']['nodes']
                    assert b.ply()==k['absolute_ply']
                    s={'1-0':1,'0-1':0,'1/2-1/2':.5}[k['result']]
                    if k['white']=='control':s=1-s
                    score[s]+=1
                    a[k['fen']].append(k['white'])
                    hist=[]
            assert not hist and chess.pgn.read_game(pg)==None
    assert len(a)==300 and all(sorted(v)==['control','trial'] for v in a.values())
    return [score[1],score[.5],score[0]],calls,nodes
if __name__=='__main__':
    assert __debug__
    for t,wdl in [('net4-product2048-match',[103,382,115]),('net4-product1024-cross-match',[122,342,136])]:
        loc=ROOT/t
        if not loc.exists():loc=ROOT.parent/t
        obs=gamefiles(loc)
        assert obs[0]==wdl
        print(t,obs,flush=True)

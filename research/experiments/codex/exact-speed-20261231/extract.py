"""Reconstruct every logged tablebase call, retaining its original result."""
import json,gzip,collections
from pathlib import Path
import chess, chess.syzygy
from speed import HERE

def extract():
    data=[]
    for f in sorted((HERE.parent/'correction-fit-20261231'/'confirm').glob('b*.json.gz')):
        for pair in json.loads(gzip.decompress(f.read_bytes())):
            for g in pair['games']:
                b=chess.Board(pair['fen'])
                remaining=[2000000]*2
                for i,(m,us,cp,d,n,fb) in enumerate(g['log']):
                    who=i%2
                    low=remaining[who]<100000
                    remaining[who]+=20000-us
                    if cp is None and not fb and d==0 and not low:
                        if len(b.piece_map())>4 or b.castling_rights:
                            assert b.legal_moves.count()==1
                            b.push_uci(m)
                            continue
                        data.append([pair['i'],g['white'],i,b.fen(),m,us,
                            g['reason']=='time' and i+1==len(g['log'])])
                    b.push_uci(m)
    return data
if __name__=='__main__':
    rows=extract()
    print(len(rows))
    (HERE/'calls.json.gz').write_bytes(gzip.compress(json.dumps(rows).encode(),mtime=0))
    totals=collections.defaultdict(list)
    for _,_,_,fen,m,us,flag in rows:
        b=chess.Board(fen)
        totals[chess.syzygy.calc_key(b,mirror=not b.turn)].append(us)
    print(sorted([(round(sum(times)/1e6,2),name,len(times),max(times)) for name,times in totals.items()],reverse=True)[:15])

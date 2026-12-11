"""Fixed-depth node totals over a wider position set (ordering-efficiency proxy)."""
import sys, random
from common import *
import chess
E,*_ = load(sys.argv[1]); D=int(sys.argv[2])
rng=random.Random(3); fens=list(BENCH[:7])
while len(fens)<30:
    b=chess.Board(rng.choice(BENCH[:7]))
    for k in range(rng.randint(2,10)):
        ms=list(b.legal_moves)
        if not ms: break
        b.push(rng.choice(ms))
    if not b.is_game_over() and b.legal_moves.count()>1: fens.append(b.fen())
tot=0; tt=0; ms=[]
for f in fens:
    mv,sc,n,t=fixed_depth(E,f,D); tot+=n; tt+=t; ms.append(mv)
print(f'{sys.argv[1]} depth={D} positions={len(fens)} total_nodes={tot} time={tt:.2f}s moves_hash={hash(tuple(ms))%100000}')

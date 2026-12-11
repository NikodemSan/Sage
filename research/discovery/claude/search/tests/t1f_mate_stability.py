"""Does an iteration report a mate score (depth>=4) that a deeper iteration later refutes?
pondering=True disables the early mate break so we can see the later iterations."""
import sys, random
from common import *
import chess
E, zengine, zs, zb, ze = load(None)
random.seed(int(sys.argv[1]) if len(sys.argv)>1 else 3)
N=int(sys.argv[2]) if len(sys.argv)>2 else 250
D=10
flag=0; mates=0; done=0
for g in range(N*4):
    if done>=N: break
    b=chess.Board()
    for k in range(random.randint(12,50)):
        ms=list(b.legal_moves)
        if not ms: break
        b.push(random.choice(ms))
    if b.is_game_over() or b.legal_moves.count()<2: continue
    fen=b.fen(); done+=1
    E.new_game(); E.pondering=True
    E.search(fen,1e9,1e9,max_depth=D,allow_rescue=False)
    E.pondering=False
    its=E.last_info['iterations']
    sc=[it['score_cp'] for it in its]; mv=[it['move'] for it in its]
    first=None
    for i,s in enumerate(sc):
        if i+1>=4 and abs(s)>zs.MATE_BOUND: first=i; break
    if first is None: continue
    mates+=1
    s0=sc[first]
    bad=False
    for s in sc[first+1:]:
        if (s0>0 and s<=zs.MATE_BOUND) or (s0<0 and s>=-zs.MATE_BOUND): bad=True
    # also: different move later with shorter mate for the winner
    better_mate = s0>0 and max(sc[first:])>s0
    if bad or better_mate:
        flag+=1
        print(('REFUTED ' if bad else 'SHORTER ')+fen, 'scores', sc, 'moves', mv[first:], flush=True)
print(f'positions={done} with_mate_score_at_d>=4={mates} flagged={flag}')

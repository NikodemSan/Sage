import sys
from common import *
import chess
E, zengine, zs, zb, ze = load(None)
Dfd = zengine.Engine(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),'weights.npz'))
fen=sys.argv[1] if len(sys.argv)>1 else '8/4k3/8/3Q4/3K4/8/8/8 w - - 0 1'
soft,hard=60,200
b=chess.Board(fen); E.new_game(); Dfd.new_game()
while not b.is_game_over(claim_draw=True) and b.ply()<120:
    if b.turn:
        mv,sc,d=E.search(b.fen(),soft,hard); E.push_own_move(E.last_move)
        ar=E.last_info.get('anti_repeat',{})
        print(f'W {mv} score={sc} depth={d} nodes={int(E.sinfo[0])} anti_repeat={ar}  fen={b.fen()}')
    else:
        mv,sc,d=Dfd.search(b.fen(),1e9,1e9,max_depth=6); Dfd.push_own_move(Dfd.last_move)
        print(f'  B {mv} score={sc}')
    b.push_uci(mv)
print(b.outcome(claim_draw=True))

import os,sys,random,json
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from t5_endgames import *
import zeval as ze
fen=sys.argv[1]; mode=sys.argv[2]; defender=sys.argv[3]; nmoves=int(sys.argv[4]) if len(sys.argv)>4 else 60
E=zengine.Engine(os.path.join(ROOT,'weights.npz')); E.new_game()
D=zengine.Engine(os.path.join(ROOT,'weights.npz'))
rng=random.Random(0); b=chess.Board(fen); us=b.turn
def stat(fen):
    E2.game_hashes=[]; E2.set_position(fen)
    return int(ze.evaluate(E2.bd,E2.st,E2.mode,E2.tbl_mg,E2.tbl_eg,E2.acc,0,E2.w1,E2.w2,E2.b2))
E2=zengine.Engine(os.path.join(ROOT,'weights.npz'))
line=[]
for i in range(nmoves):
    if b.is_game_over(claim_draw=True): print('END',b.result(claim_draw=True),b.outcome(claim_draw=True)); break
    if b.turn==us:
        dtz=tb_dtz(b)
        if mode.startswith('d'): mv,s,d=E.search(b.fen(),1e6,1e6,max_depth=int(mode[1:]))
        else: mv,s,d=E.search(b.fen(),float(mode.split(':')[1]),float(mode.split(':')[2]))
        ar=E.last_info.get('anti_repeat',{}); E.push_own_move(E.last_move)
        it=E.last_info.get('iterations',[])
        print(f"{b.fullmove_number:3d} half={b.halfmove_clock:3d} {mv} s={s} d={d} static={stat(b.fen())} dtz={dtz} AR={'T' if ar.get('triggered') else ''}{'A:'+ar.get('rescue_move','') if ar.get('accepted') else ''} normal={ar.get('normal_move','')} {b.fen().split(' ')[0]}")
        b.push_uci(mv)
    else:
        m=defend(b,defender,rng,D); b.push(m)

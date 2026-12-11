import os,sys,time,random
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from common import *
import zengine, zeval as ze
E=zengine.Engine(os.path.join(ROOT,'weights.npz'))
def ev(fen):
    E.game_hashes=[]; E.set_position(fen)
    return int(ze.evaluate(E.bd,E.st,E.mode,E.tbl_mg,E.tbl_eg,E.acc,0,E.w1,E.w2,E.b2))
def sethalf(fen,h): p=fen.split(); p[4]=str(h); return ' '.join(p)
def search(fen,d):
    E.new_game(); m,s,_=E.search(fen,1e6,1e6,max_depth=d); return m,s
def hangs(b,mv):
    """pawn push/quiet move to a square attacked by opponent and not defended by us"""
    b2=b.copy(); b2.push(mv)
    return b2.is_attacked_by(b2.turn,mv.to_square) and not b2.is_attacked_by(not b2.turn,mv.to_square)
def declines(b,mv,m0):
    return b.is_capture(chess.Move.from_uci(m0)) and not b.is_capture(mv)
H=int(sys.argv[2]) if len(sys.argv)>2 else 90
t0=time.time(); n=0; win=[]; lose=[]
for b in random_positions(6000,seed=int(sys.argv[1]),maxply=160,capture_bias=0.45):
    if time.time()-t0>150: break
    if len(b.piece_map())<5 or len(b.piece_map())>16 or b.is_check(): continue
    b.halfmove_clock=0; fen=b.fen(); e0=ev(fen)
    if not (120<=abs(e0)<=900): continue
    n+=1
    m0,s0=search(fen,8); m90,s90=search(sethalf(fen,H),8)
    if m0==m90: continue
    mv=chess.Move.from_uci(m90)
    if e0>0 and b.is_zeroing(mv) and not b.is_capture(mv) and hangs(b,mv):
        win.append((fen,m0,s0,m90,s90))
    if e0<0 and declines(b,mv,m0):
        lose.append((fen,m0,s0,m90,s90))
print('tested',n,'winning-side hangs a pawn to reset clock:',len(win),' losing-side declines capture:',len(lose))
for x in win[:8]: print('WIN-SIDE fen=%s h0:%s(%d) h%d:%s(%d)'%(x[0],x[1],x[2],H,x[3],x[4]))
for x in lose[:8]: print('LOSE-SIDE fen=%s h0:%s(%d) h%d:%s(%d)'%(x[0],x[1],x[2],H,x[3],x[4]))

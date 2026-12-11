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
def score_after(fen,mv,d):
    b=chess.Board(fen); b.push_uci(mv)
    if b.is_game_over(): return None
    b.halfmove_clock=0
    E.new_game(); _,s,_=E.search(b.fen(),1e6,1e6,max_depth=d); return -s
rng=random.Random(5); found=[]; n=0; t0=time.time()
cands=[]
for b in random_positions(4000,seed=int(sys.argv[1]) if len(sys.argv)>1 else 31,maxply=160,capture_bias=0.45):
    if len(b.piece_map())<6 or len(b.piece_map())>14 or b.is_check(): continue
    b2=b.copy(); b2.halfmove_clock=0
    if b.has_legal_en_passant(): continue
    if not list(b.legal_moves): continue
    cands.append(b2.fen())
print('candidates',len(cands))
for fen in cands:
    if time.time()-t0>140: break
    e0=ev(fen)
    if not (150<=e0<=700): continue
    n+=1
    m0,s0=search(fen,9); m90,s90=search(sethalf(fen,90),9)
    if m0!=m90:
        b=chess.Board(fen); mv=chess.Move.from_uci(m90)
        zeroing=b.is_zeroing(mv)
        a0=score_after(fen,m0,11); a90=score_after(fen,m90,11)
        if a0 is not None and a90 is not None and zeroing and abs(a0)<20000:
            found.append((a0-a90,fen,m0,m90,zeroing,s0,s90,a0,a90))
print('tested',n,'differing',len(found))
found.sort(reverse=True)
for f in found[:12]: print('loss_at_half0=%d fen=%s best(h0)=%s best(h90)=%s zeroing=%s s0=%d s90=%d deep0:%d vs %d'%f)

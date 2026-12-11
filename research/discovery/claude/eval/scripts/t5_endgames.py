"""Endgame conversion harness. Engine (Sage) plays the side to move in the start FEN.
usage: t5_endgames.py OUT.json depth|ms:SOFT:HARD scenario_spec...
"""
import os,sys,time,json,random
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from common import *
import chess.syzygy
import zengine, zboard as zb
TB=chess.syzygy.open_tablebase(os.path.join(EVALDIR,'tb'))
def npieces(b): return len(b.piece_map())
def tb_wdl(b):
    if npieces(b)>4: return None
    try: return TB.probe_wdl(b)
    except Exception: return None
def tb_dtz(b):
    try: return TB.probe_dtz(b)
    except Exception: return None
def centrality(sq): f,r=chess.square_file(sq),chess.square_rank(sq); return -max(abs(2*f-7),abs(2*r-7))
def defend(b,kind,rng,deng=None):
    ms=list(b.legal_moves)
    if kind=='random': return rng.choice(ms)
    if kind=='tb' and npieces(b)<=4:
        best=None;bk=None
        for m in ms:
            b.push(m); w=tb_wdl(b); d=tb_dtz(b); b.pop()
            if w is None: continue
            # w is from the perspective of opponent (engine) after our move; we want to minimise it,
            # then maximise distance to zeroing (|dtz|) for the engine.
            key=(w, -abs(d) if d is not None else 0, rng.random())
            if bk is None or key<bk: bk=key; best=m
        if best is not None: return best
    if kind in ('engine','tb'):
        deng.game_hashes=[]  # defender engine: no history (cheap, deterministic)
        mv,_,_=deng.search(b.fen(),1e6,1e6,max_depth=8); return chess.Move.from_uci(mv)
    # centrality: king move maximising centrality, captures first
    caps=[m for m in ms if b.is_capture(m)]
    if caps: return rng.choice(caps)
    return max(ms,key=lambda m:(centrality(m.to_square) if b.piece_at(m.from_square).piece_type==chess.KING else -9, rng.random()))
def play(fen,mode,defender,seed=0,cap=150):
    E=zengine.Engine(os.path.join(ROOT,'weights.npz')); E.new_game()
    D=zengine.Engine(os.path.join(ROOT,'weights.npz')) if defender in ('engine','tb') else None
    rng=random.Random(seed); b=chess.Board(fen); us=b.turn
    w0=tb_wdl(b); lost_win=[]; ar=0; ar_acc=0; scores=[]; depths=[]
    for ply in range(2*cap):
        if b.is_checkmate(): return dict(result='mate' if b.turn!=us else 'GOT MATED',moves=(ply+1)//2,half=b.halfmove_clock)
        if b.is_stalemate(): return dict(result='stalemate',moves=ply//2)
        if b.is_insufficient_material(): return dict(result='insufficient',moves=ply//2)
        if b.halfmove_clock>=100: return dict(result='50-move draw',moves=ply//2,lost_win=lost_win,ar=ar,last_scores=scores[-6:])
        if b.is_repetition(3): return dict(result='threefold',moves=ply//2,lost_win=lost_win,ar=ar,last_scores=scores[-6:])
        if b.turn==us:
            before=tb_wdl(b)
            if mode[0]=='d':
                mv,s,d=E.search(b.fen(),1e6,1e6,max_depth=mode[1])
            else:
                mv,s,d=E.search(b.fen(),mode[1],mode[2])
            info=E.last_info.get('anti_repeat',{})
            if info.get('triggered'): ar+=1; ar_acc+=info.get('accepted',False)
            E.push_own_move(E.last_move)
            m=chess.Move.from_uci(mv); scores.append(s); depths.append(d)
            b.push(m); after=tb_wdl(b)
            if before is not None and after is not None and before>0 and -after<before: lost_win.append((ply//2+1,mv,before,-after))
        else:
            b.push(defend(b,defender,rng,D))
    return dict(result='cap',moves=cap,lost_win=lost_win)
def gen_start(material,rng,hard=True,tries=300):
    """material e.g. 'KBNvK' -> random legal positions, white to move, TB win; pick max |DTZ| if hard."""
    w,bl=material.split('v'); best=None
    for _ in range(tries):
        b=chess.Board(None)
        sqs=rng.sample(range(64),len(w)+len(bl))
        ok=True
        for ch,sq in zip(w+bl.lower(),sqs):
            pc=chess.Piece.from_symbol(ch)
            if pc.piece_type==chess.PAWN and chess.square_rank(sq) in (0,7): ok=False
            b.set_piece_at(sq,pc)
        b.turn=chess.WHITE
        if not ok or not b.is_valid() or b.is_game_over(): continue
        if tb_wdl(b)!=2: continue
        d=abs(tb_dtz(b))
        if best is None or d>best[0]: best=(d,b.fen())
        if not hard: break
    return best[1]
if __name__=='__main__':
    out=sys.argv[1]; m=sys.argv[2]
    mode=('d',int(m[1:])) if m.startswith('d') else ('t',float(m.split(':')[1]),float(m.split(':')[2]))
    res=[]; t0=time.time()
    for spec in sys.argv[3:]:
        name,fen,defender,seed=spec.split('|'); 
        if fen.startswith('gen:'):
            fen=gen_start(fen[4:],random.Random(int(seed)),hard=True)
        t=time.time(); r=play(fen,mode,defender,int(seed)); r.update(name=name,fen=fen,defender=defender,mode=m,secs=round(time.time()-t,1))
        print(json.dumps(r),flush=True); res.append(r)
    json.dump(res,open(out,'w'),indent=1)

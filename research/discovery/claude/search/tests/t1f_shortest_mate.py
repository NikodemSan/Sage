"""Early mate break (|score|>MATE_BOUND at depth>=4) plays a longer mate; verify with an exact python-chess solver."""
from common import *
import chess
E, zengine, zs, zb, ze = load(None)
def mate_in(b, n):
    """True if side to move mates in <= n moves (exhaustive)."""
    for m in b.legal_moves:
        b.push(m)
        if b.is_checkmate(): b.pop(); return True
        if n>1 and not b.is_game_over():
            ok=True
            for r in b.legal_moves:
                b.push(r); good=mate_in(b,n-1); b.pop()
                if not good: ok=False; break
            if ok: b.pop(); return True
        b.pop()
    return False
def dist(fen, mv, nmax=4):
    b=chess.Board(fen); b.push_uci(mv)
    if b.is_checkmate(): return 1
    for n in range(1,nmax):
        if all((lambda bb: (bb.push(r), mate_in(bb,n), bb.pop())[1])(b) for r in list(b.legal_moves)): return n+1
    return None
for fen in ['1K6/3Q4/4p3/k2n4/2R5/8/2p5/8 w - - 0 1','2K5/7k/8/3R4/nQ6/2p5/7p/8 w - - 0 1']:
    E.new_game(); mv,sc,d=E.search(fen,1e9,1e9)
    b=chess.Board(fen)
    best=min(((dist(fen,m.uci()) or 99),m.uci()) for m in b.legal_moves)
    print(f'{fen}: engine plays {mv} score={sc} (mate in {(30000-sc+1)//2}) stopped at depth {d}; exact: {mv} mates in {dist(fen,mv)}, shortest is {best[1]} mate in {best[0]}')

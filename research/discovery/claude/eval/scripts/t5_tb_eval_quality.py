import os,sys,random
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from common import *
import chess.syzygy, zengine, zeval as ze
TB=chess.syzygy.open_tablebase(os.path.join(EVALDIR,'tb'))
E=zengine.Engine(os.path.join(ROOT,'weights.npz'))
def ev(fen):
    E.game_hashes=[]; E.set_position(fen)
    return int(ze.evaluate(E.bd,E.st,E.mode,E.tbl_mg,E.tbl_eg,E.acc,0,E.w1,E.w2,E.b2))
rng=random.Random(3)
def sample(mat,n):
    w,bl=mat.split('v'); out=[]
    while len(out)<n:
        b=chess.Board(None); sqs=rng.sample(range(64),len(w)+len(bl)); ok=True
        for ch,sq in zip(w+bl.lower(),sqs):
            pc=chess.Piece.from_symbol(ch)
            if pc.piece_type==chess.PAWN and chess.square_rank(sq) in (0,7): ok=False
            b.set_piece_at(sq,pc)
        b.turn=rng.random()<0.5
        if ok and b.is_valid() and not b.is_game_over() and not any(b.is_capture(m) for m in b.legal_moves): out.append(b)
    return out
print('material  n  | mean eval (white-POV) by TB result: W-win / draw / B-win | %% sign-correct | %% of white wins eval>=300')
for mat in ['KQvK','KRvK','KPvK','KBNvK','KBBvK','KQvKR','KRvKR','KRvKB','KRvKN','KQvKQ','KRvKP','KQvKP','KBvKP','KPvKP','KPPvK','KRPvK']:
    res={2:[],0:[],-2:[]}; correct=0;tot=0
    for b in sample(mat,250):
        w=TB.probe_wdl(b); w=w if b.turn else -w
        w=2 if w>0 else (-2 if w<0 else 0)
        e=ev(b.fen()); e=e if b.turn else -e
        res[w].append(e); tot+=1
        if (w>0 and e>=100) or (w<0 and e<=-100) or (w==0 and abs(e)<100): correct+=1
    f=lambda l:'%6.0f(%3d)'%(np.mean(l),len(l)) if l else '     -     '
    big=np.mean([x>=300 for x in res[2]])*100 if res[2] else float('nan')
    print(f'{mat:7s} {tot} | {f(res[2])} / {f(res[0])} / {f(res[-2])} | {correct/tot*100:5.1f}% | {big:5.1f}%')

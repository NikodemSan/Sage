import chess, itertools, random
random.seed(0)
light=[s for s in chess.SQUARES if (chess.square_file(s)+chess.square_rank(s))%2==1]
found=[];blunder=[]
sqs=list(chess.SQUARES)
for wk in sqs:
  for bk in [chess.A8,chess.H8,chess.A1,chess.H1,chess.B8,chess.A7]:
    if chess.square_distance(wk,bk)<2: continue
    for wb in light:
      for bb in light:
        if len({wk,bk,wb,bb})<4: continue
        b=chess.Board(None); b.set_piece_at(wk,chess.Piece(chess.KING,1)); b.set_piece_at(bk,chess.Piece(chess.KING,0))
        b.set_piece_at(wb,chess.Piece(chess.BISHOP,1)); b.set_piece_at(bb,chess.Piece(chess.BISHOP,0)); b.turn=chess.WHITE
        if not b.is_valid(): continue
        for m in b.legal_moves:
            b.push(m)
            if b.is_checkmate(): found.append((b.copy(), m))
            b.pop()
print(len(found),'mate-in-1 KBvKB positions; examples:')
for bb_,m in found[:3]:
    bb_.pop() if False else None
seen=set()
for b,m in found[:5]:
    b.pop(); print(b.fen(), m.uci()); 

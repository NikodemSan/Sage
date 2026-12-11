import chess, random
def rand_pos(rng, white=('Q','R'), black=('R','N','P'), side=None):
    while True:
        b=chess.Board(None)
        sq=rng.sample(range(64), 2+len(white)+len(black))
        b.set_piece_at(sq[0],chess.Piece(chess.KING,True)); b.set_piece_at(sq[1],chess.Piece(chess.KING,False))
        ok=True
        for i,p in enumerate(list(white)+list(black)):
            s=sq[2+i]; col = i < len(white)
            pc=chess.Piece.from_symbol(p if col else p.lower())
            if pc.piece_type==chess.PAWN and chess.square_rank(s) in (0,7): ok=False
            b.set_piece_at(s,pc)
        if not ok: continue
        b.turn = rng.random()<0.5 if side is None else side
        if b.is_valid() and not b.is_game_over() and b.legal_moves.count()>1: return b

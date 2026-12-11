from mkpatch import make
Q_OLD = """    if not has_legal_move(bd, st, undo, hs, mvbuf[ply]):
        return -MATE + ply if incheck else 0
    if st[ST_HALF] >= 100"""
Q_NEW = """    if st[ST_HALF] >= 100"""
make('noql_q', [('zsearch.py', Q_OLD, Q_NEW)])
RFP_OLD = "return static_eval if has_legal_move(bd, st, undo, hs, mvbuf[ply]) else 0"
NM_OLD = "has_non_pawn(bd, side) and has_legal_move(bd, st, undo, hs, mvbuf[ply])"
make('noql_all', [('zsearch.py', Q_OLD, Q_NEW), ('zsearch.py', RFP_OLD, 'return static_eval'),
                  ('zsearch.py', NM_OLD, 'has_non_pawn(bd, side)')])
# defer: only check stalemate in qsearch when stand-pat would return (not in check)
Q_DEF = """    if st[ST_HALF] >= 100"""
make('defer_q', [('zsearch.py', Q_OLD, Q_NEW),
  ('zsearch.py', """        if stand >= beta:
            return stand
        if stand > alpha:
            alpha = stand
        n = gen_moves(bd, st, mvbuf[ply], True)""",
   """        if stand >= beta:
            if not has_legal_move(bd, st, undo, hs, mvbuf[ply]):
                return 0
            return stand
        if stand > alpha:
            alpha = stand
        n = gen_moves(bd, st, mvbuf[ply], True)""")])

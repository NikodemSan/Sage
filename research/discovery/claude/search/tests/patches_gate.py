from mkpatch import make
Q_OLD = """    if not has_legal_move(bd, st, undo, hs, mvbuf[ply]):
        return -MATE + ply if incheck else 0"""
Q_NEW = """    hh = w1.shape[1]
    npc = (int(acc[ply, 1, hh + 12 + side]) >> 16) & 0xF
    if not incheck and npc == 0 and not has_legal_move(bd, st, undo, hs, mvbuf[ply]):
        return 0"""
RFP_OLD = "            return static_eval if has_legal_move(bd, st, undo, hs, mvbuf[ply]) else 0"
RFP_NEW = """            if ((int(acc[ply, 1, w1.shape[1] + 12 + side]) >> 16) & 0xF) != 0:
                return static_eval
            return static_eval if has_legal_move(bd, st, undo, hs, mvbuf[ply]) else 0"""
NM_OLD = "has_non_pawn(bd, side) and has_legal_move(bd, st, undo, hs, mvbuf[ply])"
make('gate_ql', [('zsearch.py', Q_OLD, Q_NEW), ('zsearch.py', RFP_OLD, RFP_NEW), ('zsearch.py', NM_OLD, 'has_non_pawn(bd, side)')])

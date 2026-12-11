from mkpatch import make
R = [
 ('zengine.py', 'self.sinfo = np.zeros(11, dtype=np.int64)', 'self.sinfo = np.zeros(32, dtype=np.int64)'),
 # qsearch
 ('zsearch.py', """    sinfo[SI_NODES] += 1
    check_time(sinfo, tinfo)
    if sinfo[SI_STOP]:
        return 0
    ply = st[ST_PLY]
    if CORRECTIONS""", """    sinfo[SI_NODES] += 1
    sinfo[11] += 1
    check_time(sinfo, tinfo)
    if sinfo[SI_STOP]:
        return 0
    ply = st[ST_PLY]
    sinfo[18] += 1
    if CORRECTIONS"""),
 ('zsearch.py', """    if not has_legal_move(bd, st, undo, hs, mvbuf[ply]):
        return -MATE + ply if incheck else 0""", """    sinfo[12] += 1
    if incheck: sinfo[24] += 1
    if not has_legal_move(bd, st, undo, hs, mvbuf[ply]):
        sinfo[13] += 1
        return -MATE + ply if incheck else 0"""),
 ('zsearch.py', """        stand = evaluate(bd, st, mode, tbl_mg, tbl_eg, acc, ply, w1, w2, b2)
        if stand >= beta:
            return stand""", """        stand = evaluate(bd, st, mode, tbl_mg, tbl_eg, acc, ply, w1, w2, b2)
        sinfo[14] += 1
        if stand >= beta:
            sinfo[25] += 1
            return stand"""),
 ('zsearch.py', """        if not make_move(bd, st, undo, hs, m):
            continue
        legal += 1
        score = -qsearch(""", """        sinfo[21] += 1
        if not make_move(bd, st, undo, hs, m):
            continue
        legal += 1
        score = -qsearch("""),
 # negamax
 ('zsearch.py', """        static_eval = evaluate(bd, st, mode, tbl_mg, tbl_eg, acc, ply, w1, w2, b2)
        if tt_hit:""", """        static_eval = evaluate(bd, st, mode, tbl_mg, tbl_eg, acc, ply, w1, w2, b2)
        sinfo[15] += 1
        if tt_hit:"""),
 ('zsearch.py', "            return static_eval if has_legal_move(bd, st, undo, hs, mvbuf[ply]) else 0",
  "            sinfo[16] += 1\n            return static_eval if has_legal_move(bd, st, undo, hs, mvbuf[ply]) else 0"),
 ('zsearch.py', "            r = 3 + depth // 3", "            sinfo[17] += 1\n            r = 3 + depth // 3"),
 ('zsearch.py', """    n = gen_moves(bd, st, mv, False)
    score_moves(""", """    n = gen_moves(bd, st, mv, False)
    sinfo[19] += 1
    sinfo[22] += n
    score_moves("""),
 ('zsearch.py', """        if not make_move(bd, st, undo, hs, m):
            continue
        if is_root:""", """        sinfo[20] += 1
        if not make_move(bd, st, undo, hs, m):
            continue
        if is_root:"""),
 ('zsearch.py', """            if tt_flag == TT_EXACT:
                return tt_score""", """            if tt_flag == TT_EXACT:
                sinfo[23] += 1
                return tt_score"""),
]
make('counters', R)
R2 = R + [('zsearch.py', """                if discard:
                    # The exchange""", """                if discard:
                    sinfo[26] += 1
                    # The exchange"""),
          ('zsearch.py', """    n = gen_moves(bd, st, mv, False)
    sinfo[19] += 1""", """    if tt_move == 0: sinfo[27] += 1
    n = gen_moves(bd, st, mv, False)
    sinfo[19] += 1"""),
          ('zsearch.py', """            if depth <= 5 and legal >= lmp_limit:
                continue
            if futile:
                continue""", """            if depth <= 5 and legal >= lmp_limit:
                sinfo[28] += 1
                continue
            if futile:
                sinfo[29] += 1
                continue"""),
          ('zsearch.py', """            if score >= beta:
                if score > MATE_BOUND:""", """            if score >= beta:
                sinfo[30] += 1
                if score > MATE_BOUND:"""),
]
make('counters2', R2)

from mkpatch import make
OLD = """        if legal > 0 and is_quiet and not pv_node and not incheck:
            if depth <= 5 and legal >= lmp_limit:
                continue
            if futile:
                continue
        if mode >= 1:
            nn_push(bd, st, m, acc, ply, w1)
        if not make_move(bd, st, undo, hs, m):
            continue"""
NEW = """        prune_cand = False
        if legal > 0 and is_quiet and not pv_node and not incheck:
            if depth <= 5 and legal >= lmp_limit:
                prune_cand = True
            if futile:
                prune_cand = True
        if mode >= 1:
            nn_push(bd, st, m, acc, ply, w1)
        if not make_move(bd, st, undo, hs, m):
            continue
        if prune_cand:
            nk2 = st[ST_KSQ_W] if st[ST_SIDE] == WHITE else st[ST_KSQ_B]
            if not attacked(bd, nk2, side):
                unmake_move(bd, st, undo, m)
                continue"""
make('check_exempt', [('zsearch.py', OLD, NEW)])

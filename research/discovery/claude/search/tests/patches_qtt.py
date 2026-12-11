from mkpatch import make
import patches_gate as G  # also builds gate_ql (idempotent)
R = [
 ('zsearch.py', "@fixed(int64(int8[::1], int32[::1], int32[:, ::1], int64[::1], int32[:, ::1], int32[:, ::1], int64, int64, int64[::1], float64[::1], int64, int32[:, ::1], int32[:, ::1], int32[:, :, ::1], int16[:, ::1], int16[::1], int32, int64))",
  "@fixed(int64(int8[::1], int32[::1], int32[:, ::1], int64[::1], int32[:, ::1], int32[:, ::1], int64, int64, int64[::1], float64[::1], int64, int32[:, ::1], int32[:, ::1], int32[:, :, ::1], int16[:, ::1], int16[::1], int32, int64, int64[::1], int64[::1]))"),
 ('zsearch.py', "def qsearch(bd, st, undo, hs, mvbuf, scbuf, alpha, beta, sinfo, tinfo, mode, tbl_mg, tbl_eg, acc, w1, w2, b2, qply):",
  "def qsearch(bd, st, undo, hs, mvbuf, scbuf, alpha, beta, sinfo, tinfo, mode, tbl_mg, tbl_eg, acc, w1, w2, b2, qply, tt_key, tt_data):"),
 ('zsearch.py', "acc, w1, w2, b2, qply + 1)", "acc, w1, w2, b2, qply + 1, tt_key, tt_data)"),
 ('zsearch.py', "acc, w1, w2, b2, 0)", "acc, w1, w2, b2, 0, tt_key, tt_data)"),
 # probe after repetition check
 ('zsearch.py', """    if st[ST_HALF] >= 100 or is_repetition(hs, st[ST_HISTLEN], ply, st[ST_HALF]):
        return 0
    if incheck:
        stand = -INF""", """    if st[ST_HALF] >= 100 or is_repetition(hs, st[ST_HISTLEN], ply, st[ST_HALF]):
        return 0
    qkey = hs[st[ST_HISTLEN] + ply]
    qidx = qkey & TT_MASK
    qttm = 0
    if tt_key[qidx] == qkey:
        qd = tt_data[qidx]
        qts = int((qd >> 21) & 0xFFFF) - 32768
        qtf = int((qd >> 45) & 0x3)
        qttm = int(qd & 0x1FFFFF)
        if qts > MATE_BOUND:
            qts -= ply
        elif qts < -MATE_BOUND:
            qts += ply
        if qtf == TT_EXACT or (qtf == TT_LOWER and qts >= beta) or (qtf == TT_UPPER and qts <= alpha):
            return qts
    q_alpha0 = alpha
    if incheck:
        stand = -INF"""),
 ('zsearch.py', """        if stand >= beta:
            return stand
        if stand > alpha:
            alpha = stand
        n = gen_moves(bd, st, mvbuf[ply], True)""", """        if stand >= beta:
            if tt_key[qidx] == 0 or ((tt_data[qidx] >> 37) & 0xFF) == 0 or ((tt_data[qidx] >> 47) & 0xFF) != sinfo[SI_GEN]:
                tt_store(tt_key, tt_data, qkey, 0, stand, 0, TT_LOWER, ply, sinfo[SI_GEN])
            return stand
        if stand > alpha:
            alpha = stand
        n = gen_moves(bd, st, mvbuf[ply], True)"""),
 ('zsearch.py', """        else:
            sc[i] = 0
    best = stand""", """        else:
            sc[i] = 0
        if m == qttm:
            sc[i] += 5000000
    best = stand
    qbest_move = 0"""),
 ('zsearch.py', """        if score > best:
            best = score
            if score > alpha:
                alpha = score
                if alpha >= beta:
                    return best
    if stand == -INF and legal == 0:
        return -MATE + ply
    return best""", """        if score > best:
            best = score
            if score > alpha:
                alpha = score
                qbest_move = m
                if alpha >= beta:
                    break
    if stand == -INF and legal == 0:
        return -MATE + ply
    if tt_key[qidx] == 0 or ((tt_data[qidx] >> 37) & 0xFF) == 0 or ((tt_data[qidx] >> 47) & 0xFF) != sinfo[SI_GEN]:
        qf = TT_LOWER if best >= beta else (TT_EXACT if best > q_alpha0 else TT_UPPER)
        tt_store(tt_key, tt_data, qkey, qbest_move, best, 0, qf, ply, sinfo[SI_GEN])
    return best"""),
]
make('qtt', R)
make('qtt_gate', [(f, o, n) for (f, o, n) in R] + [])

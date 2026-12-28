"""Exact shortening of quiet suffixes. Keep the original selection for ambiguous ties."""
PROCEDURE = """
# Once the bulk test is true, remaining quiet moves are all skipped. The
# selection sort swaps them with lower-ranked captures, so keep sorting when
# tactical ties or dynamic score changes could affect the order.
CAN_SHORTEN = FUT_MULT >= 0 and bool(np.all(LMR[:, 1:] >= LMR[:, :-1]))


@fixed((int32[::1], int32[::1], int64, int64))
def tactical_tail(mv, sc, start, n):
    first = -1
    second = -1
    for j in range(start, n):
        if mv[j] & (F_CAPTURE | M_PROMO):
            if sc[j] >= SC_GOOD_CAP:
                return n
            if first < 0:
                first = j
            elif second < 0 and sc[j] != sc[first]:
                second = j
            else:
                return n
    if first < 0:
        return start
    mv[start] = mv[first]
    sc[start] = sc[first]
    if second < 0:
        return start + 1
    mv[start + 1] = mv[second]
    sc[start + 1] = sc[second]
    return start + 2


"""

def shorten(s):
    key='@fixed((int8[::1], int32[::1], int32[::1], int64, int64, int32[::1]))\ndef pick_next'
    assert s.count(key)==1
    s=s.replace(key,PROCEDURE.lstrip()+key)
    a='''    for i in range(n):
        m = pick_next(bd, mv, sc, n, i, sbuf)
        move_score = sc[i]'''
    b='''    swept = False
    i = -1
    while i + 1 < n:
        i += 1
        m = pick_next(bd, mv, sc, n, i, sbuf)
        move_score = sc[i]'''
    assert s.count(a)==1
    s=s.replace(a,b)
    a='''                if depth <= 8 and legal >= lmp_limit:
                    continue
                if not incheck and lmr_d <= 8 and static_eval + FUT_BASE + FUT_MULT * lmr_d <= alpha:
                    continue'''
    b='''                if ((depth <= 8 and legal >= lmp_limit)
                        or (not incheck and lmr_d <= 8 and static_eval + FUT_BASE + FUT_MULT * lmr_d <= alpha)):
                    if CAN_SHORTEN and not swept:
                        n = tactical_tail(mv, sc, i + 1, n)
                        swept = True
                    continue'''
    assert s.count(a)==1
    return s.replace(a,b)

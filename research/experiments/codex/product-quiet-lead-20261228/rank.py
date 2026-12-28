@njit(cache=True, nogil=True)
def lead_index(bd, mv, sc, i, n, side, king, last, earlier):
    best = i
    top = -1000000
    for j in range(i, n):
        raw = sc[j]
        if raw < -49152 or raw > 49152:
            continue
        ix = lead_keys(bd, side, king, last, earlier, mv[j], raw)
        s = 0
        for k in range(len(ix)):
            s += _LEAD_WEIGHTS[ix[k]]
        if s > top:
            top, best = s, j
    return best

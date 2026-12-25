"""Source fragment appended to the frozen model by build.py."""


@njit(cache=True, nogil=True)
def rank_remaining(bd, mv, sc, i, n, side, enemy_king, pieces, prev, prev2,
                   history, cont):
    # This function is called once when the first non-hash quiet reaches
    # the front. The TT move, if generated, has already been tried.
    a = np.empty(240, np.int16)
    attacks(bd, a)
    for j in range(i, n):
        m = mv[j]
        if m & ((1 << 17) | (7 << 14)):
            continue
        fr = m & 127
        to = (m >> 7) & 127
        pt = bd[fr]*120 + to
        h = history[side, fr*120+to]
        c1 = cont[prev,pt] if prev >= 0 else 0
        c2 = cont[prev2,pt] if prev2 >= 0 else 0
        old = sc[j]
        idx = keys(bd, a, side, enemy_king, pieces, prev2, m, old, h, c1, c2)
        s = 0
        for k in range(len(idx)):
            s += WEIGHTS[idx[k]]
        # All packed values fit strictly between bad and good captures.
        sc[j] = 2*s + int(old >= 88000000)

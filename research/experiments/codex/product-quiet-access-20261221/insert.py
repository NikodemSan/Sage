"""Instrumentation snippets. Compiled into a private diagnostic copy of Product."""
JOURNAL = """
@njit(cache=False, inline='always')
def record_write(tt, tag, arg, old):
    if tt[JBASE] > 0:
        slot = JBASE + tt[JBASE]
        if slot + 2 >= len(tt):
            raise ValueError('write log is full')
        tt[slot] = tag
        tt[slot+1] = arg
        tt[slot+2] = old
        tt[JBASE] += 3


@fixed((int64[::1], int32[:, ::1], int16[:, ::1], int32[:, ::1], int32[:, ::1]))
def undo_writes(tt, history, cont, caphist, corr):
    while tt[JBASE] > 1:
        tt[JBASE] -= 3
        jj = JBASE + tt[JBASE]
        tag = tt[jj]
        arg = tt[jj+1]
        old = tt[jj+2]
        if tag >= 0:
            tt[tag] = arg
            tt[tag+1] = old
        elif tag == -1:
            history[arg >> 16, arg & 65535] = old
        elif tag == -2:
            cont[arg >> 16, arg & 65535] = old
        elif tag == -3:
            caphist[arg >> 16, arg & 65535] = old
        elif tag == -4:
            corr[arg >> 16, arg & 65535] = old
        else:
            raise ValueError('invalid table tag')
    tt[JBASE] = 0


"""

SETUP = """
    pending = (sinfo[13] != 0 and not is_root and not pv_node and not incheck
               and excluded == 0 and 3 <= depth <= 6 and abs(alpha) <= 600 and beta == alpha+1)
    group_start = 0
    group_end = 0
"""

# A sampled menu is enumerated at the instant normal ordering gets to the
# first non-TT quiet, before the first such move can be pruned or searched.
FORK = """
        if pending and m != tt_move and not (m & (F_CAPTURE | M_PROMO)):
            pending = False
            sinfo[14] += 1
            z = key ^ (np.int64(sinfo[SI_NODES]) * 0x521cfd3b) ^ (np.int64(ply) * 0x784a7c15)
            z ^= z >> 27
            z *= 0x45d9f3b
            z ^= z >> 24
            if (z & 31) == 0:
                group_start = HEADER + STRIDE * sinfo[15]
                sinfo[16] += 1
                # Scratch below the parent is written before read. At the
                # parent and above, use private copies throughout.
                ba = np.empty_like(acc)
                ba[:ply+1] = acc[:ply+1]
                bm = np.empty_like(mvbuf)
                bc = np.empty_like(scbuf)
                pmoves = mv.copy()
                psc = sc.copy()
                psbuf = sbuf.copy()
                pieces = np.zeros(4, np.int64)
                for sq64 in range(64):
                    pieces[sq64 // 16] |= np.int64(bd[SQ120[sq64]]) << (4*(sq64 % 16))
                for j in range(i, n):
                    alt = pmoves[j] if j == i else pick_next(bd, pmoves, psc, n, j, psbuf)
                    if alt == tt_move or (alt & (F_CAPTURE | M_PROMO)):
                        continue
                    at = HEADER + STRIDE * sinfo[15]
                    if at + STRIDE > len(sinfo):
                        raise ValueError('row buffer full')
                    f0 = alt & M_FROM
                    t0 = (alt & M_TO) >> 7
                    p0 = bd[f0]
                    pt0 = p0 * 120 + t0
                    for step in range(2):
                        extra = 1-step if sinfo[13] == 2 else step
                        bb = bd.copy()
                        bs = st.copy()
                        bh = hs.copy()
                        bu = undo.copy()
                        # Restore the exact ancestor validity bits. An ensure()
                        # may materialise ancestors but cannot change valid rows.
                        for anc in range(ply+1):
                            for view in range(2):
                                ba[anc,view,w1.shape[1]] = acc[anc,view,w1.shape[1]]
                        nn_push(bb, bs, alt, ba, ply, w1)
                        if not make_move(bb, bs, bu, bh, alt):
                            if step:
                                raise ValueError('inconsistent legality')
                            break
                        if step == 0:
                            sinfo[at] = key
                            sinfo[at+1] = sinfo[SI_NODES]
                            sinfo[at+2] = ply
                            sinfo[at+3] = depth
                            sinfo[at+4] = side
                            sinfo[at+5] = legal
                            sinfo[at+6] = static_eval
                            sinfo[at+7] = alpha
                            sinfo[at+8] = improving
                            sinfo[at+9] = cut_node
                            sinfo[at+10] = acc[ply,0,w1.shape[1]+15]
                            sinfo[at+11] = tt_move
                            sinfo[at+12] = prev_pt
                            sinfo[at+13] = prev2_pt
                            for ii in range(4):
                                sinfo[at+14+ii] = pieces[ii]
                            sinfo[at+18] = st[ST_CASTLE]
                            sinfo[at+19] = alt
                            sinfo[at+20] = p0
                            sinfo[at+21] = j
                            sinfo[at+22] = psc[j]
                            sinfo[at+23] = history[side,f0*120+t0]
                            sinfo[at+24] = cont[prev_pt,pt0] if prev_pt >= 0 else 0
                            sinfo[at+25] = cont[prev2_pt,pt0] if prev2_pt >= 0 else 0
                            tsq = bs[ST_KSQ_W] if bs[ST_SIDE] == WHITE else bs[ST_KSQ_B]
                            sinfo[at+26] = attacked(bb, tsq, side)
                            sinfo[at+37] = tt_depth
                            sinfo[at+38] = st[ST_EP]
                            sinfo[at+39] = sinfo[16]
                            sinfo[15] += 1
                        bk = killers.copy()
                        bco = counter.copy()
                        bss = ss.copy()
                        bsb = sbuf.copy()
                        bss[row, SS_PT] = pt0
                        bss[row+1, SS_DEXT] = ss[row, SS_DEXT]
                        bi = sinfo[:HEADER].copy()
                        bi[12:] = 0
                        bi[12] = 250000
                        bi[SI_NODES] = 0
                        bi[SI_CHECK] = 0
                        if tt[JBASE] != 0:
                            raise ValueError('fork within a fork')
                        tt[JBASE] = 1
                        value = -negamax(bb, bs, bu, bh, bm, bc, depth-1+extra, -alpha-1, -alpha,
                                         bi, tinfo, tt, bk, history, cont, caphist, bco, bss, bsb,
                                         corr, mode, tbl_mg, tbl_eg, ba, w1, w2, b2, yes, not cut_node)
                        undo_writes(tt, history, cont, caphist, corr)
                        sinfo[at+27+2*extra] = value
                        sinfo[at+28+2*extra] = -bi[SI_NODES] if bi[SI_STOP] else bi[SI_NODES]
                        sinfo[17] += bi[SI_NODES]
                group_end = HEADER + STRIDE * sinfo[15]
        mark = 0
        if group_end > group_start and not (m & (F_CAPTURE | M_PROMO)):
            for rr in range(group_start, group_end, STRIDE):
                if sinfo[rr+19] == m:
                    if sinfo[rr+21] != i or sinfo[rr+22] != move_score:
                        raise ValueError('ordering drift')
                    mark = rr
                    sinfo[mark+31] = 1
                    break
"""

AFTER = """
        if mark:
            sinfo[mark+31] = 3 if sinfo[SI_STOP] else 2
            sinfo[mark+32] = score
            sinfo[mark+33] = sinfo[SI_NODES] - root_n0
            sinfo[mark+34] = red
"""

DONE = """
    if group_end > group_start:
        for ix0 in range(group_start, group_end, STRIDE):
            sinfo[ix0+35] = best
            sinfo[ix0+36] = 1
"""

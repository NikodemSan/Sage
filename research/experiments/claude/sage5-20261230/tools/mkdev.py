import pathlib
D=pathlib.Path(__file__).resolve().parent/'players/dev'
f=D/'zsearch.py'; s=f.read_text()
def r(a,b,n=1):
    global s; c=s.count(a); assert c==n,(c,a[:200]); s=s.replace(a,b)
r("    ASP_WINDOW=25,\n)","""    ASP_WINDOW=25,
    # --- switches for ideas under test; 0 = off = previous behaviour ---
    CORR_MODE=0, CORR_RATE=40, CORR_PAWN_W=32, CORR_NP_W=32, CORR_CONT_W=32, CORR_MINOR_W=0,
    RAZOR=0, RFP_MID=0, QS_MID=0, SPROB=0, DEEPER=0, CONT4=0, PRIOR_BONUS=0, PAWNHIST=0,
    TTPV=0, LMR_CUT=1, NEGEXT=0, CAPFUT=0, OPPW=0, HINDSIGHT=0, ASP_MID=0, ASP_MULT=3.0, TT_WAY2=0, TT_BITS=23,
)""")
r("TT_BITS = 23\nTT_SIZE = 1 << TT_BITS\nTT_MASK = TT_SIZE - 1\n","")
r("globals().update(PARAMS)\n","globals().update(PARAMS)\nTT_SIZE = 1 << TT_BITS\nTT_MASK = TT_SIZE - 1\n")
r("SS_EVAL, SS_PT, SS_EXCL, SS_DEXT = 0, 1, 2, 3","SS_EVAL, SS_PT, SS_EXCL, SS_DEXT, SS_MOVE, SS_RED = 0, 1, 2, 3, 4, 5")
r('("ss", np.int64, (SS_ROWS, 4))','("ss", np.int64, (SS_ROWS, 6))')
r('    ("corr", np.int32, (2, CORR_SIZE)),','''    ("corr", np.int32, (2, CORR_SIZE)),
    ("corrnp", np.int16, (3, 2, CORR_SIZE)),
    ("corrcont", np.int16, (PT_SIZE, PT_SIZE) if CORR_MODE else (1, 1)),
    ("pawnhist", np.int16, (1024, PT_SIZE) if PAWNHIST else (1, 1)),''')
# TT: pv bit, two-way buckets
r("def tt_pack(move, score, depth, flag, gen):","def tt_pack(move, score, depth, flag, gen, pv):")
r("@fixed((int64, int64, int64, int64, int64))\ndef tt_pack","@fixed((int64, int64, int64, int64, int64, int64))\ndef tt_pack")
r("| (np.int64(gen) << 47)","| (np.int64(gen) << 47) | (np.int64(pv) << 55)")
r("@fixed((int64[::1], int64))\ndef tt_raw","""@njit(cache=False, inline='always')
def tt_find(tt, key):
    idx = key & TT_MASK
    if TT_WAY2:
        idx &= ~np.int64(1)
        if ((tt[2 * idx] ^ key) & KEY_HI) != 0 and ((tt[2 * idx + 2] ^ key) & KEY_HI) == 0:
            idx += 1
    return idx


@fixed((int64[::1], int64))
def tt_raw""")
r("int64, int64, int64, int64, int64, int64, int64, int64))\ndef tt_store(tt, key, move, score, depth, flag, ply, gen, raw_eval):\n    idx = key & TT_MASK\n",
"""int64, int64, int64, int64, int64, int64, int64, int64, int64))
def tt_store(tt, key, move, score, depth, flag, ply, gen, raw_eval, pv):
    idx = tt_find(tt, key)
    if TT_WAY2 and not tt_match(tt, idx, key):
        a = tt[2 * idx + 1]
        b = tt[2 * idx + 3]
        va = ((a >> 37) & 0xFF) - 8 * ((gen - ((a >> 47) & 0xFF)) & 0xFF)
        vb = ((b >> 37) & 0xFF) - 8 * ((gen - ((b >> 47) & 0xFF)) & 0xFF)
        if vb < va:
            idx += 1
""")
r("tt_pack(move, score, depth, flag, gen)\n","tt_pack(move, score, depth, flag, gen, pv)\n")
r("    idx = key & TT_MASK\n    tt_hit = tt_match","    idx = tt_find(tt, key)\n    tt_hit = tt_match")
r("    idx = key & TT_MASK\n    tt_move = 0\n    tt_hit = False","    idx = tt_find(tt, key)\n    tt_pv = pv_node\n    tt_move = 0\n    tt_hit = False")
r("        idx = key & TT_MASK\n        if not tt_match","        idx = int(tt_find(tt, np.int64(key)))\n        if not tt_match")
r("        raw = int(tt_raw(tt, idx))\n        tt_hit = True","        raw = int(tt_raw(tt, idx))\n        tt_hit = True\n        if TTPV and (data >> 55) & 1:\n            tt_pv = True")
# correction history
r("@fixed((int8[::1], int32[::1], int32[::1], int64, int64, int32[:, ::1], int32[:, ::1], int16[:, ::1],\n        int32[:, ::1], int64, int64, int64, int64))\ndef score_moves(bd, mv, sc, n, tt_move, killers, history, cont, caphist, ply, prev_pt, prev2_pt, counter_move):",
'''MIX = (np.uint64(0x9E3779B97F4A7C15), np.uint64(0xC2B2AE3D27D4EB4F), np.uint64(0x165667B19E3779F9),
       np.uint64(0x27D4EB2F165667C5), np.uint64(0xD6E8FEB86659FD93))


@fixed((int32[::1], int64))
def piece_key(st, which):
    """Table index for one side's pieces without pawns (0 white, 1 black) or all minors and kings (2)."""
    bb = st.view(np.uint64)
    if which < 2:
        own = bb[COLOUR + which]
        h = ((own & bb[TYPE + 2]) * MIX[0]) ^ ((own & bb[TYPE + 3]) * MIX[1])
        h = (h ^ (h >> np.uint64(29))) + (own & bb[TYPE + 4]) * MIX[2]
        h = (h ^ (h >> np.uint64(31))) + (own & bb[TYPE + 5]) * MIX[3]
        h = (h ^ (h >> np.uint64(30))) + (own & bb[TYPE + 6]) * MIX[4]
    else:
        own = bb[COLOUR]
        minors = bb[TYPE + 2]
        h = (minors * MIX[0]) ^ (bb[TYPE + 3] * MIX[1])
        h = (h ^ (h >> np.uint64(29))) + bb[TYPE + 6] * MIX[2]
        h = (h ^ (h >> np.uint64(31))) + ((minors | bb[TYPE + 3] | bb[TYPE + 6]) & own) * MIX[3]
    h = (h ^ (h >> np.uint64(32))) * MIX[1]
    return np.int64(h >> np.uint64(50))


CORR_LIM = 1024


@njit(cache=False, inline='always')
def corr_static(corr, corrnp, corrcont, st, side, pkey, p1, p2, raw):
    if not CORR_MODE:
        return corrected(corr, side, pkey, raw)
    v = corr[side, pkey & (CORR_SIZE - 1)] * CORR_PAWN_W
    if CORR_NP_W:
        v += (np.int64(corrnp[0, side, piece_key(st, 0)]) + corrnp[1, side, piece_key(st, 1)]) * CORR_NP_W
    if CORR_MINOR_W:
        v += np.int64(corrnp[2, side, piece_key(st, 2)]) * CORR_MINOR_W
    if CORR_CONT_W and p1 >= 0 and p2 >= 0:
        v += np.int64(corrcont[p2, p1]) * CORR_CONT_W
    v = raw + v // CORR_LIM
    return min(MATE_BOUND - 1, max(-MATE_BOUND + 1, v))


@njit(cache=False, inline='always')
def corr_learn(corr, corrnp, corrcont, st, side, pkey, p1, p2, diff, depth):
    b = min(CORR_LIM // 4, max(-CORR_LIM // 4, diff * depth * CORR_RATE // 128))
    a = abs(b)
    i = pkey & (CORR_SIZE - 1)
    corr[side, i] += b - np.int64(corr[side, i]) * a // CORR_LIM
    if CORR_NP_W:
        for c in range(2):
            j = piece_key(st, c)
            corrnp[c, side, j] += b - np.int64(corrnp[c, side, j]) * a // CORR_LIM
    if CORR_MINOR_W:
        j = piece_key(st, 2)
        corrnp[2, side, j] += b - np.int64(corrnp[2, side, j]) * a // CORR_LIM
    if CORR_CONT_W and p1 >= 0 and p2 >= 0:
        corrcont[p2, p1] += b - np.int64(corrcont[p2, p1]) * a // CORR_LIM


@fixed((int8[::1], int32[::1], int32[::1], int64, int64, int32[:, ::1], int32[:, ::1], int16[:, ::1],
        int32[:, ::1], int64, int64, int64, int64, int64, int16[:, ::1], int64))
def score_moves(bd, mv, sc, n, tt_move, killers, history, cont, caphist, ply, prev_pt, prev2_pt, counter_move, prev4_pt, pawnhist, ph):''')
r("            if prev2_pt >= 0:\n                s += cont[prev2_pt, pt]\n            sc[i] = s","            if prev2_pt >= 0:\n                s += cont[prev2_pt, pt]\n            if CONT4 and prev4_pt >= 0:\n                s += cont[prev4_pt, pt] // 2\n            if PAWNHIST:\n                s += pawnhist[ph, pt]\n            sc[i] = s")
r("ply, prev_pt, prev2_pt, counter_move)\n\n    best","ply, prev_pt, prev2_pt, counter_move, prev4_pt, pawnhist, ph)\n\n    best")
r("            if prev2_pt >= 0:\n                hscore += cont[prev2_pt, pt]\n","            if prev2_pt >= 0:\n                hscore += cont[prev2_pt, pt]\n            if CONT4 and prev4_pt >= 0:\n                hscore += cont[prev4_pt, pt] // 2\n            if PAWNHIST:\n                hscore += pawnhist[ph, pt]\n")
r("                            hist_update(cont, prev2_pt, pt, bonus)\n","                            hist_update(cont, prev2_pt, pt, bonus)\n                        if CONT4 and prev4_pt >= 0:\n                            hist_update(cont, prev4_pt, pt, bonus // 2)\n                        if PAWNHIST:\n                            hist_update(pawnhist, ph, pt, bonus)\n")
r("                                hist_update(cont, prev2_pt, ppt, -bonus)\n","                                hist_update(cont, prev2_pt, ppt, -bonus)\n                            if CONT4 and prev4_pt >= 0:\n                                hist_update(cont, prev4_pt, ppt, -bonus // 2)\n                            if PAWNHIST:\n                                hist_update(pawnhist, ph, ppt, -bonus)\n")
r("    counter_move = counter[prev_pt] if prev_pt >= 0 else 0\n","    counter_move = counter[prev_pt] if prev_pt >= 0 else 0\n    prev4_pt = ss[row - 4, SS_PT] if ply >= 4 else -1\n    ph = np.int64(st[ST_PAWN_KEY]) & 1023\n")
r('    corr = state["corr"][:]\n','    corr = state["corr"][:]\n    corrnp = state["corrnp"][:]\n    corrcont = state["corrcont"][:]\n',2)
r('    cont = state["cont"][:]\n','    cont = state["cont"][:]\n    pawnhist = state["pawnhist"][:]\n')
r('    undo = state["undo"][:]\n    hs = state["hs"][:]\n    sinfo = state["sinfo"][:]\n    tinfo = state["tinfo"][:]\n    mvbuf','    undo = state["undo"][:]\n    hs = state["hs"][:]\n    sinfo = state["sinfo"][:]\n    tinfo = state["tinfo"][:]\n    ss = state["ss"][:]\n    mvbuf')
r("        stand = corrected(corr, side, st[ST_PAWN_KEY], raw)\n","        qrow = ply + SS_OFF\n        stand = corr_static(corr, corrnp, corrcont, st, side, np.int64(st[ST_PAWN_KEY]), ss[qrow - 1, SS_PT] if ply >= 1 else -1, ss[qrow - 2, SS_PT] if ply >= 2 else -1, raw)\n")
r("        legal += 1\n        score = -qsearch","        legal += 1\n        if CORR_MODE:\n            ss[ply + SS_OFF, SS_PT] = p * 120 + ((m & M_TO) >> 7)\n        score = -qsearch")
r("        static_eval = corrected(corr, side, pkey, raw)\n","        static_eval = corr_static(corr, corrnp, corrcont, st, side, pkey, ss[row - 1, SS_PT] if ply >= 1 else -1, ss[row - 2, SS_PT] if ply >= 2 else -1, raw)\n")
r("            corr_update(corr, side, pkey, best - raw, depth)\n","            if CORR_MODE:\n                corr_learn(corr, corrnp, corrcont, st, side, pkey, prev_pt, prev2_pt, best - ss[row, SS_EVAL], depth)\n            else:\n                corr_update(corr, side, pkey, best - raw, depth)\n")
# stores
r("0, TT_LOWER, ply, sinfo[SI_GEN], raw)","0, TT_LOWER, ply, sinfo[SI_GEN], raw, 0)")
r("best, 0, flag, ply, sinfo[SI_GEN], raw)","best, 0, flag, ply, sinfo[SI_GEN], raw, 1 if TTPV and tt_hit and (data >> 55) & 1 else 0)")
r("    raw = EVAL_NONE\n    if tt_hit:\n        data","    raw = EVAL_NONE\n    data = np.int64(0)\n    if tt_hit:\n        data")
r("best, depth, flag, ply, sinfo[SI_GEN], raw)","best, depth, flag, ply, sinfo[SI_GEN], raw, 1 if TTPV and tt_pv else 0)")
r("                tt_store(tt, key, 0, stand, 0, TT_LOWER","                if QS_MID and abs(stand) < MATE_BOUND:\n                    stand = (stand + beta) // 2\n                tt_store(tt, key, 0, stand, 0, TT_LOWER")
# node-level pruning
r("""    do_null = False
    if not pv_node and not incheck and excluded == 0:
""","""    opp_worse = False
    if (OPPW or HINDSIGHT) and not incheck and ply >= 1 and ss[row - 1, SS_EVAL] != EVAL_NONE:
        opp_worse = ss[row, SS_EVAL] > -ss[row - 1, SS_EVAL] + 2
        if HINDSIGHT and excluded == 0:
            pr = ss[row - 1, SS_RED]
            if pr >= 3 and not opp_worse:
                depth += 1
            elif pr >= 2 and depth >= 2 and ss[row, SS_EVAL] + ss[row - 1, SS_EVAL] > 120:
                depth -= 1
    do_null = False
    if not pv_node and not incheck and excluded == 0:
        if RAZOR and depth <= 4 and static_eval + RAZOR + RAZOR * depth * depth <= alpha and abs(alpha) < MATE_BOUND:
            v = qsearch(work, alpha, beta, mode, acc, w1, w2)
            if v <= alpha or sinfo[SI_STOP]:
                return v
""")
r("(RFP_IMPROVING if improving else 0)) >= beta and static_eval < MATE_BOUND:\n            return static_eval\n","(RFP_IMPROVING if improving else 0) - (OPPW if OPPW and opp_worse else 0)) >= beta and static_eval < MATE_BOUND:\n            if RFP_MID and beta > -MATE_BOUND:\n                return (static_eval + beta) // 2\n            return static_eval\n")
r("    se_ok = (not is_root","""    if SPROB and not pv_node and excluded == 0 and tt_hit and tt_flag != TT_UPPER and tt_depth >= depth - 4 and tt_score >= beta + SPROB and abs(beta) < MATE_BOUND and abs(tt_score) < MATE_BOUND:
        return beta + SPROB

    se_ok = (not is_root""")
r("            ss[row + 1, SS_DEXT] = ss[row, SS_DEXT]\n            a_depth","            ss[row + 1, SS_DEXT] = ss[row, SS_DEXT]\n            ss[row, SS_MOVE] = 0\n            ss[row, SS_RED] = 0\n            a_depth")
r("            elif tt_score >= beta:\n                tt_ext = -1\n","            elif tt_score >= beta:\n                tt_ext = -2 if NEGEXT and not pv_node else -1\n            elif NEGEXT and cut_node:\n                tt_ext = -1\n")
r("            elif depth <= 8 and move_score < SC_GOOD_CAP and not see_ge","""            elif CAPFUT and is_capture and not incheck and (m & M_PROMO) == 0 and depth <= 6 and static_eval + CAPFUT + CAPFUT * depth + PIECE_VAL[bd[to]] <= alpha:
                continue
            elif depth <= 8 and move_score < SC_GOOD_CAP and not see_ge""")
r("            if cut_node:\n                red += 1\n","            if cut_node:\n                red += LMR_CUT\n            if TTPV and tt_pv and not pv_node:\n                red -= 1\n")
r("        ss[row, SS_PT] = pt\n","        ss[row, SS_PT] = pt\n        ss[row, SS_MOVE] = m\n")
r("            c_cut = yes\n            if stage == 0:\n","            c_cut = yes\n            ss[row, SS_RED] = red if stage == 0 else 0\n            if stage == 0:\n")
r("            if stage == 0:\n                stage = 1\n","""            if stage == 0:
                stage = 1
                if DEEPER:
                    if score > best + 40 + 2 * new_depth:
                        new_depth += 1
                    elif score < best + 8 and not is_root:
                        new_depth -= 1
                    if new_depth <= c_depth:
                        if pv_node and score < beta:
                            stage = 2
                        else:
                            break
""")
r("    if excluded == 0:\n        flag = TT_EXACT","""    if PRIOR_BONUS and best <= alpha_orig and excluded == 0 and ply >= 1 and prev_pt >= 0:
        pm = ss[row - 1, SS_MOVE]
        if pm != 0 and (pm & F_CAPTURE) == 0 and (pm & M_PROMO) == 0:
            bonus = max(50, min(HIST_BONUS_MULT * depth - HIST_BONUS_SUB, HIST_BONUS_MAX)) * PRIOR_BONUS // 100
            hist_update(history, side ^ 1, (pm & M_FROM) * 120 + ((pm & M_TO) >> 7), bonus)
            if prev2_pt >= 0:
                hist_update(cont, prev2_pt, prev_pt, bonus)

    if excluded == 0:
        flag = TT_EXACT""")
i=s.index("from zboard import ("); j=s.index(")",i); blk=s[i:j]
for n in ("COLOUR","TYPE"):
    if n not in blk.replace('PIECE_TYPE',''): blk+=" "+n+",\n"
s=s[:i]+blk+s[j:]
f.write_text(s)
f=D/'zengine.py'; s=f.read_text()
r("        self.corr[:] = 0\n","        self.corr[:] = 0\n        for k in ('corrnp', 'corrcont', 'pawnhist'):\n            self._storage[k][:] = 0\n")
r("""                if score <= alpha:
                    alpha = max(-zs.INF, alpha - window * 3)
                    window *= 3
                    continue
                if score >= beta:
                    beta = min(zs.INF, beta + window * 3)
                    window *= 3
                    continue""","""                if score <= alpha:
                    if zs.ASP_MID:
                        beta = (alpha + beta) // 2
                        fails = 0
                    alpha = max(-zs.INF, alpha - int(window * zs.ASP_MULT))
                    window = int(window * zs.ASP_MULT)
                    continue
                if score >= beta:
                    beta = min(zs.INF, beta + int(window * zs.ASP_MULT))
                    window = int(window * zs.ASP_MULT)
                    if zs.ASP_MID and fails < 3:
                        fails += 1
                    continue""")
r("            while True:\n                self.sinfo[zs.SI_ROOT_BEST] = 0","            fails = 0\n            while True:\n                self.sinfo[zs.SI_ROOT_BEST] = 0")
r("score = zs.negamax(self._work, depth, alpha","score = zs.negamax(self._work, max(1, depth - fails), alpha")
f.write_text(s)
print('ok')

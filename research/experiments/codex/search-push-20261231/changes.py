"""Generate the 15-switch study. All changes are relative to pinned 6.5."""
from build import ROOT, replace, base, speed, save
NAMES = ["defer", "fraction", "ttpath", "qsorder", "pawnlearn",
         "recapture", "depthcredit", "bound", "qshorizon", "null",
         "fastcut", "singular", "risk", "failhistory", "clock"]

def generate(frozen=None):
    s = speed(base())
    def change(old, new):
        nonlocal s
        s = replace(s, old, new)

    # Fractional reductions for quiet moves. Keep the integer table for pruning.
    change("LMR_UNIT = 1024", """FINE = np.zeros((64, 64), dtype=np.int32)
for _d in range(1, 64):
    for _m in range(1, 64):
        FINE[_d, _m] = round(1024 * (LMR_BASE + math.log(_d)*math.log(_m)/LMR_DIV))
LMR_UNIT = 1024""")
    change("            if LMR_FINE:\n                red >>= 10", """            if switches & 4 and is_quiet:
                # Replace floor(base) - floor(history) plus rounded correction
                # with a single rounding. Keep the other integer adjustments.
                di, mi = min(depth, 63), min(legal, 63)
                red -= LMR[di, mi] - hscore // LMR_HIST_DIV + ((extra + 512) >> 10)
                red += (FINE[di, mi] - hscore * 1024 // LMR_HIST_DIV + extra + 512) >> 10
            if LMR_FINE:
                red >>= 10""")
    # Remember prior principal variations across transpositions, including qsearch.
    for old in ("TTPV and tt_hit", "TTPV and (data", "TTPV and tt_pv and", "TTPV and tt_pv else"):
        change(old,old.replace("TTPV","(switches & 8)"))
    change("                - (OPPW if OPPW and opp_worse else 0)", """                - (OPPW if OPPW and opp_worse else 0)
                + (36 if (switches & 8) and tt_pv else 0)""")
    # History among captures on equally valuable victims in qsearch.
    change("            if m & M_PROMO:\n                sc[i] +=", """            if switches & 16:
                pt = bd[m & M_FROM] * 120 + ((m & M_TO) >> 7)
                sc[i] += max(-110, min(110, caphist[pt, vic] // 48))
            if m & M_PROMO:
                sc[i] +=""")
    # Expanded context on successful TT and LMR re-search updates.
    change("                return tt_score\n\n    thr", """                    if switches & 32:
                        hist_update(pawnhist, np.int64(st[ST_PAWN_KEY]) & 1023, bd[fr]*120+to, bonus//2)
                        if ply >= 2 and ss[row-2, SS_PT] >= 0:
                            hist_update(cont, ss[row-2, SS_PT], bd[fr]*120+to, bonus//2)
                return tt_score

    thr""")
    change("                move_update(history, cont, 0, -1, prev_pt, prev2_pt, pt, bonus)", """                move_update(history, cont, 0, -1, prev_pt, prev2_pt, pt, bonus)
                if switches & 32:
                    hist_update(pawnhist, ph, pt, bonus//2)""")
    # Protect important recaptures near the PV, bounded by the double-extension budget.
    change("        new_depth = depth - 1 + ext", """        if (switches & 64 and pv_node and not is_root and ext == 0 and is_capture
                and not gives_check and depth >= 3 and prev_pt >= 0 and prev_pt % 120 == to
                and (ss[row - 1, SS_MOVE] & F_CAPTURE) and ss[row, SS_DEXT] < 4
                and caphist[pt, undo[ply, 0] if undo[ply, 0] > 0 else WP] > 1200):
            ext = 1
        new_depth = depth - 1 + ext""")
    # Reduce unpromising late quiet moves at depth two as well.
    change("        # PVS with LMR.", """        if switches & 128 and depth == 2 and legal >= 4 and is_quiet and not pv_node and not incheck and not gives_check and hscore < 0 and static_eval + 50 < alpha:
            red = 1
        # PVS with LMR.""")
    # Dampen soft bounds to avoid large unjustified swings in the parent.
    change("if RFP_MID and beta > -MATE_BOUND:", "if switches & 256 and beta > -MATE_BOUND:")
    change("        FH_MAIN\n", "        (switches & 256)\n")
    change("    if FH_QS and", "    if switches & 256 and")
    # Aggressively terminate low-value qsearch tails away from captures on the last square.
    change("                QS_LIMIT\n                and legal >= QS_LIMIT", """                switches & 512
                and not pv_node and legal >= 2 and best > -MATE_BOUND""")
    change("            if QSFUTSEE and fut_base <= alpha:", "            if switches & 512 and not pv_node and fut_base + 50 <= alpha:")
    # Earlier null move in richer positions only.
    change("            and ss[row, SS_EVAL] >= beta - 20 * depth + 180", """            and ss[row, SS_EVAL] >= beta - 20 * depth + (
                104 if switches & 1024 and cut_node and acc[ply, 0, w1.shape[1]+15] >= 10 else 180)""")
    # Exploit near-depth TT lower bounds and reduce stale TT moves.
    change("        SPROB\n", "        (switches & 2048)\n")
    change("        and tt_depth >= depth - 4\n        and tt_score >= beta + SPROB", """        and cut_node and not incheck and depth >= 4
        and tt_depth >= depth - 3
        and tt_score >= beta + 210""")
    change("        return beta + SPROB", "        return beta + 210")
    change("        tt_move == 0\n        and depth >= IIR_DEPTH", """        (tt_move == 0 or (switches & 2048 and cut_node and tt_depth + 5 < depth))
        and depth >= IIR_DEPTH""")
    # Quiet singular tests can buy another ply, substantially non-singular TT moves lose one.
    change("                    and v < se_beta - SE_DOUBLE_MARGIN", """                    and v < se_beta - (8 if switches & 4096 and not (tt_move & (F_CAPTURE | M_PROMO)) else SE_DOUBLE_MARGIN)""")
    change("                tt_ext = -2 if NEGEXT and not pv_node else -1", """                tt_ext = -2 if switches & 4096 and not pv_node and v >= se_beta+25 else -1""")
    change("            elif NEGEXT and cut_node:", "            elif switches & 4096 and cut_node and v >= se_beta+25:")
    # Wider pruning margins when correction terms cancel, fractional reduction for uncertainty.
    change("    if (\n        EVALHIST", """    if switches & 8192 and raw != EVAL_NONE:
        pa = corr[side, pkey & (CORR_SIZE-1)] * CORR_PAWN_W // CORR_LIM
        other = ss[row, SS_EVAL] - raw - pa
        corr_abs += min(72, 2 * (abs(pa) + abs(other) - abs(pa+other)))
    if (
        EVALHIST""")
    # Penalise a quiet predecessor refuted by the first move.
    change("                    reward(\n", """                    if (switches & 16384 and legal == 1 and ply >= 2 and prev_pt >= 0
                            and prev2_pt >= 0 and not (ss[row-1,SS_MOVE] & (F_CAPTURE | M_PROMO))
                            and excluded == 0 and not incheck and best >= beta + 30):
                        hist_update(cont, prev2_pt, prev_pt, -(malus // 2))
                    reward(
""".rstrip()+"\n")
    driver = (ROOT/'zengine.py').read_text(encoding='utf8')
    driver = replace(driver, "            limit = soft_ms * factor", """            if self._storage["switches"][0] & 32768 and depth >= 7:
                instability = 0.55 * instability + float(changed)
                if stable >= 5 and abs(score - iter_prev) < 12:
                    factor *= 0.74
                elif instability > 0.45 or abs(score - iter_prev) >= 32:
                    factor *= min(1.6, 1.12 + 0.28 * instability)
            limit = soft_ms * factor""")
    if frozen is not None:
        s = s.replace('switches = state["switches"][0]', 'switches = ' + str(frozen))
        driver = driver.replace('self._storage["switches"][0] & 32768', str(frozen & 32768))
    save(s, driver)

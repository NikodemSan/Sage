"""Search: iterative deepening (driver in zengine), PVS alpha-beta with a transposition table,
quiescence search with SEE pruning and TT use, null-move pruning (verified at high depth),
reverse futility, futility, late move pruning, history and SEE pruning, singular extensions,
late move reductions guided by history, killers, countermoves, butterfly, continuation and
capture histories, an improving heuristic and check extensions.

Time is checked against a wall-clock deadline every 256 nodes through numba's objmode.
"""

import math
import os
import time

import numpy as np
from numba import int8, int16, int32, int64, float64, boolean, njit, objmode

from zboard import (
    fixed,    BK, BP, EMPTY, OFF, F_CAPTURE, F_CASTLE, F_EP, M_FROM, M_PROMO, M_TO, PIECE_TYPE, PIECE_VAL, SQ120, ST_HALF,
    ST_HISTLEN, ST_KSQ_B, ST_KSQ_W, ST_PLY, ST_SIDE, WHITE, WK, WN, WP, attacked, gen_moves,
    PAWN_KEY_MASK, ST_PAWN_KEY, make_move, make_null, unmake_move, unmake_null, K_OFF, N_OFF, PIECE_COLOR, SQ64, Z_PIECE,
)
from zeval import evaluate, nn_push

MATE = 30000
MATE_BOUND = 29000
INF = 32000
DRAW = 0
EVAL_NONE = -32001
STAGED_TT = False
FAST_LEGAL = os.environ.get('SAGE_STAGE3_FAST_LEGAL','1') == '1'
CORRECTIONS = os.environ.get('SAGE_STAGE3_CORRECTIONS','1') == '1'

TT_BITS = 23
TT_SIZE = 1 << TT_BITS
TT_MASK = TT_SIZE - 1
TT_EXACT, TT_LOWER, TT_UPPER = 1, 2, 3

# sinfo layout
SI_NODES, SI_STOP, SI_CHECK, SI_ROOT_BEST, SI_ROOT_SCORE, SI_GEN, SI_SELDEPTH, SI_ROOT_DEPTH, SI_ROOT_SIDE, SI_CONTEMPT, SI_AVOID_REVISIT, SI_BEST_NODES = range(12)
SI_NODE_CAP, SI_FORCE_ROOT = 12, 13
SI_W_KEY, SI_W_MOVE, SI_W_PROMOTE, SI_W_MAIN, SI_W_QS, SI_W_TT, SI_W_LIST, SI_W_PICKED, SI_W_SEARCHED, SI_W_REDUCED, SI_W_FULL, SI_W_DEPTH, SI_W_ALPHA, SI_W_BETA, SI_W_RESULT, SI_W_SCORE_RANK, SI_W_LEGAL_RANK, SI_W_SCORE, SI_W_HISTORY, SI_W_SEE, SI_W_REDUCTION, SI_W_TRACE_DEPTH, SI_W_PICK_DEPTH, SI_W_FULL_DEPTH, SI_W_HASH_MOVE, SI_W_STAND, SI_W_CUT, SI_W_PV, SI_W_POLICY_COUNT = range(14, 43)
SI_W_ALT, SI_W_TOTAL_LMP, SI_W_DISPLACED, SI_W_FIRST_QUIET, SI_W_SURVIVE, SI_W_FIRST_SURVIVE, SI_W_ADMITTED, SI_W_RAISED, SI_W_CUTOFF, SI_W_REPLY_LMP, SI_W_REPLY_DISPLACED, SI_W_REPLY_SURVIVE, SI_W_REPLY_PRIOR_CAP, SI_W_REPLY_FAILLOW, SI_W_REPLY_MARGIN, SI_W_ALT_DEPTH, SI_W_ALT_RANK, SI_W_ALT_RED, SI_W_ALT_FULL, SI_W_ALT_FAILLOW, SI_W_ALT_MARGIN, SI_W_ALT_PRIOR_CAP = range(43, 65)
SI_SIZE = 128 + 768 * 32

# --- tunable search parameters ------------------------------------------------------------
# Defaults below; override with a params.json next to this file ({"NAME": value, ...}) or the
# environment variable SAGE_PARAMS="NAME=value,NAME=value". Read once at import, before the
# numba functions compile, so they become compile-time constants.
PARAMS = dict(
    RFP_DEPTH=8, RFP_MARGIN=75, RFP_IMPROVING=60,
    NMP_BASE=3, NMP_DEPTH_DIV=3, NMP_EVAL_DIV=200, NMP_VERIFY_DEPTH=12,
    IIR_DEPTH=4,
    SE_DEPTH=7, SE_MARGIN=2, SE_DOUBLE_MARGIN=25,
    LMR_BASE=0.8, LMR_DIV=2.2, LMR_HIST_DIV=8000,
    LMP_BASE=3, FUT_BASE=100, FUT_MULT=100, HIST_PRUNE=3000,
    SEE_QUIET=25, SEE_CAPTURE=90, QS_FUTILITY=150,
    HIST_BONUS_MULT=250, HIST_BONUS_SUB=200, HIST_BONUS_MAX=2000,
    ASP_WINDOW=25,
)


def _load_params():
    import json
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'params.json')
    if os.path.exists(path):
        with open(path) as f:
            for k, v in json.load(f).items():
                if k in PARAMS:
                    PARAMS[k] = type(PARAMS[k])(v)
    for item in os.environ.get('SAGE_PARAMS', '').split(','):
        if '=' in item:
            k, v = item.split('=', 1)
            if k.strip() in PARAMS:
                PARAMS[k.strip()] = type(PARAMS[k.strip()])(float(v))


_load_params()
globals().update(PARAMS)

# Search stack columns (row = ply + SS_OFF so that ply-4 is still addressable)
SS_OFF = 4
SS_EVAL, SS_PT, SS_EXCL, SS_DEXT = 0, 1, 2, 3
SS_ROWS = 128 + 2 + 2 * SS_OFF

# History tables are indexed by piece*120 + to-square (mailbox) for continuation/capture
# history and by side, from*120 + to for the butterfly table.
PT_SIZE = 13 * 120
HIST_MAX = 16384

# Late move reduction table (quiet moves)
LMR = np.zeros((64, 64), dtype=np.int32)
for _d in range(1, 64):
    for _m in range(1, 64):
        LMR[_d, _m] = int(LMR_BASE + math.log(_d) * math.log(_m) / LMR_DIV)

# Move ordering buckets
SC_TT = 1 << 30
SC_GOOD_CAP = 100_000_000
SC_KILLER1 = 90_000_000
SC_KILLER2 = 89_000_000
SC_COUNTER = 88_000_000
SC_BAD_CAP = -50_000_000
SC_UNDERPROMO = -60_000_000
SC_TRIED = 1        # marks a move that was searched (after picking)
SC_SKIPPED = 0      # marks a move that was pruned or illegal


@fixed((int64, int64, int64, int64, int64))
def tt_pack(move, score, depth, flag, gen):
    return (np.int64(move) & 0x1FFFFF) | (np.int64(score + 32768) << 21) | (np.int64(depth) << 37) | (np.int64(flag) << 45) | (np.int64(gen) << 47)


# Transposition table: one int64[2 * TT_SIZE] array, slot i = (tt[2i], tt[2i+1]) so a probe
# touches one cache line. tt[2i] holds the key with its low 16 bits replaced by the raw static
# eval (the index already fixes the key's low TT_BITS bits, so key bits 16.. identify it).
# tt[2i+1] holds the packed move/score/depth/flag/generation word.
KEY_HI = ~np.int64(0xFFFF)


@fixed((int64[::1], int64, int64))
def tt_match(tt, idx, key):
    return ((tt[2 * idx] ^ key) & KEY_HI) == 0


@fixed((int64[::1], int64))
def tt_raw(tt, idx):
    return ((tt[2 * idx] & 0xFFFF) ^ 0x8000) - 0x8000


@fixed((int64[::1], int64, int64, int64, int64, int64, int64, int64, int64))
def tt_store(tt, key, move, score, depth, flag, ply, gen, raw_eval):
    idx = key & TT_MASK
    if score > MATE_BOUND:
        score += ply
    elif score < -MATE_BOUND:
        score -= ply
    old = tt[2 * idx + 1]
    old_depth = (old >> 37) & 0xFF
    old_gen = (old >> 47) & 0xFF
    if tt_match(tt, idx, key):
        # same position: keep the deeper entry unless it is from an older search or we have exact
        if old_gen == gen and old_depth > depth + 2 and flag != TT_EXACT:
            return
        if move == 0:
            move = int(old & 0x1FFFFF)
    elif old_gen == gen and old_depth > depth + 4 and tt[2 * idx] != 0:
        # a different position searched much deeper in this search is worth more
        return
    tt[2 * idx] = (key & KEY_HI) | (raw_eval & 0xFFFF)
    tt[2 * idx + 1] = tt_pack(move, score, depth, flag, gen)


@fixed((int8[::1], int64, int64))
def least_attacker(bd, to, side):
    """Square of the least valuable piece of `side` attacking `to` (0 when there is none)."""
    if side == WHITE:
        if bd[to - 11] == WP:
            return to - 11
        if bd[to - 9] == WP:
            return to - 9
        off = 0
    else:
        if bd[to + 11] == BP:
            return to + 11
        if bd[to + 9] == BP:
            return to + 9
        off = 6
    kn = WN + off
    for i in range(8):
        s = to + N_OFF[i]
        if bd[s] == kn:
            return s
    best = 0
    best_t = 99
    for i in range(8):
        d = K_OFF[i]
        diag = (d == -11) or (d == -9) or (d == 9) or (d == 11)
        t = to + d
        while True:
            p = bd[t]
            if p == OFF:
                break
            if p != EMPTY:
                if PIECE_COLOR[p] == side:
                    tp = PIECE_TYPE[p]
                    if (tp == 5 or (diag and tp == 3) or ((not diag) and tp == 4)) and tp < best_t:
                        best = t
                        best_t = tp
                break
            t += d
    if best != 0:
        return best
    kg = WK + off
    for i in range(8):
        s = to + K_OFF[i]
        if bd[s] == kg:
            return s
    return 0


@fixed((int8[::1], int64, int64, int32[::1]))
def see_ge(bd, m, threshold, sbuf):
    """Static exchange evaluation: does move m win at least `threshold` centipawns?
    Pieces are lifted off the board while exchanging (so x-rays appear) and restored."""
    if m & F_CASTLE:
        return threshold <= 0
    fr = m & M_FROM
    to = (m & M_TO) >> 7
    att = bd[fr]
    vic = bd[to]
    gain = 100 if (m & F_EP) else PIECE_VAL[vic]
    if m & M_PROMO:
        gain += 800 if ((m & M_PROMO) >> 14) == 5 else 0
    swap = gain - threshold
    if swap < 0:
        return False
    swap = PIECE_VAL[att] - swap
    if (m & M_PROMO) and ((m & M_PROMO) >> 14) == 5:
        swap += 800
    if swap <= 0:
        return True
    side = PIECE_COLOR[att]
    n = 0
    sbuf[0] = fr
    sbuf[1] = att
    n = 1
    bd[fr] = EMPTY
    if m & F_EP:
        csq = to - 10 if side == WHITE else to + 10
        sbuf[2] = csq
        sbuf[3] = bd[csq]
        bd[csq] = EMPTY
        n = 2
    stm = side
    res = 1
    while True:
        stm ^= 1
        s = least_attacker(bd, to, stm)
        if s == 0:
            break
        p = bd[s]
        res ^= 1
        if PIECE_TYPE[p] == 6:
            # the king may only capture when the other side has nothing left to recapture with
            if least_attacker(bd, to, stm ^ 1) != 0:
                res ^= 1
            break
        swap = PIECE_VAL[p] - swap
        if swap < res:
            break
        sbuf[2 * n] = s
        sbuf[2 * n + 1] = p
        n += 1
        bd[s] = EMPTY
    for k in range(n - 1, -1, -1):
        bd[sbuf[2 * k]] = sbuf[2 * k + 1]
    return res == 1


@njit(cache=False, inline='always')
def hist_update(table, i, j, bonus):
    """Gravity update keeping |entry| below HIST_MAX."""
    v = np.int64(table[i, j])
    v += bonus - v * abs(bonus) // HIST_MAX
    table[i, j] = v


# Correction history: running average of (search score - static eval) per pawn structure,
# added to the static evaluation. Entries are in 1/CORR_GRAIN centipawns.
CORR_SIZE = 16384
CORR_GRAIN = 256
CORR_MAX = 64 * CORR_GRAIN
assert (CORR_SIZE - 1) <= PAWN_KEY_MASK


@fixed((int8[::1],))
def pawn_key(bd):
    h = np.int64(0)
    for s in range(64):
        sq = SQ120[s]
        p = bd[sq]
        if p == WP or p == BP:
            h ^= Z_PIECE[p, sq]
    return h


@fixed((int32[:, ::1], int64, int64, int64))
def corrected(corr, side, pkey, raw):
    v = raw + corr[side, pkey & (CORR_SIZE - 1)] // CORR_GRAIN
    if v > MATE_BOUND - 1:
        v = MATE_BOUND - 1
    elif v < -MATE_BOUND + 1:
        v = -MATE_BOUND + 1
    return v


@fixed((int32[:, ::1], int64, int64, int64, int64))
def corr_update(corr, side, pkey, diff, depth):
    i = pkey & (CORR_SIZE - 1)
    w = min(depth + 1, 16)
    v = (np.int64(corr[side, i]) * (256 - w) + diff * CORR_GRAIN * w) // 256
    if v > CORR_MAX:
        v = CORR_MAX
    elif v < -CORR_MAX:
        v = -CORR_MAX
    corr[side, i] = v


@fixed((int8[::1], int32[::1], int32[::1], int64, int64, int32[:, ::1], int32[:, ::1], int16[:, ::1],
        int32[:, ::1], int64, int64, int64, int64))
def score_moves(bd, mv, sc, n, tt_move, killers, history, cont, caphist, ply, prev_pt, prev2_pt, counter_move):
    k1 = killers[ply, 0]
    k2 = killers[ply, 1]
    for i in range(n):
        m = mv[i]
        if m == tt_move:
            sc[i] = SC_TT
            continue
        fr = m & M_FROM
        to = (m & M_TO) >> 7
        p = bd[fr]
        promo = (m & M_PROMO) >> 14
        if m & F_CAPTURE:
            vic = bd[to]
            if vic == EMPTY:
                vic = WP
            s = SC_GOOD_CAP + PIECE_VAL[vic] * 100 + caphist[p * 120 + to, vic]
            if promo:
                s += 80000 if promo == 5 else -SC_GOOD_CAP + SC_UNDERPROMO
            sc[i] = s
        elif promo:
            sc[i] = SC_GOOD_CAP + 80000 if promo == 5 else SC_UNDERPROMO
        elif m == k1:
            sc[i] = SC_KILLER1
        elif m == k2:
            sc[i] = SC_KILLER2
        elif m == counter_move:
            sc[i] = SC_COUNTER
        else:
            side = 0 if p <= 6 else 1
            pt = p * 120 + to
            s = history[side, fr * 120 + to]
            if prev_pt >= 0:
                s += cont[prev_pt, pt]
            if prev2_pt >= 0:
                s += cont[prev2_pt, pt]
            sc[i] = s


@fixed((int8[::1], int32[::1], int32[::1], int64, int64, int32[::1]))
def pick_next(bd, mv, sc, n, i, sbuf):
    """Selection-sort step. Captures that look good by MVV but lose material by SEE are
    demoted below the quiet moves the first time they reach the front."""
    while True:
        best = i
        bs = sc[i]
        for j in range(i + 1, n):
            if sc[j] > bs:
                bs = sc[j]
                best = j
        if best != i:
            tm = mv[i]
            mv[i] = mv[best]
            mv[best] = tm
            ts = sc[i]
            sc[i] = sc[best]
            sc[best] = ts
        m = mv[i]
        if bs >= SC_GOOD_CAP and bs < SC_TT and (m & F_CAPTURE) and not (m & M_PROMO):
            fr = m & M_FROM
            to = (m & M_TO) >> 7
            vic = bd[to]
            if vic != EMPTY and PIECE_VAL[bd[fr]] > PIECE_VAL[vic] and not see_ge(bd, m, 0, sbuf):
                sc[i] = SC_BAD_CAP + PIECE_VAL[vic] * 100
                continue
        return m


@fixed((int64[::1], int64, int64, int64))
def is_repetition(hs, hl, ply, half):
    """Draw when the position occurred once before strictly inside the search tree, or twice
    before counting the game history (a true threefold). Null branches are approximate."""
    matches = 0
    cur = hs[hl + ply]
    i = ply - 2
    lim = ply - half
    if lim < -hl:
        lim = -hl
    while i >= lim:
        if hs[hl + i] == cur:
            if i > 0:
                return True
            matches += 1
            if matches >= 2:
                return True
        i -= 2
    return False


@fixed((int64[::1], int64, int64, int64))
def is_revisit(hs, hl, ply, half):
    """True when the current position has occurred previously in the reversible history."""
    cur = hs[hl + ply]
    i = ply - 2
    lim = ply - half
    if lim < -hl:
        lim = -hl
    while i >= lim:
        if hs[hl + i] == cur:
            return True
        i -= 2
    return False


@fixed((int8[::1], int64))
def has_non_pawn(bd, side):
    if side == WHITE:
        for s in range(64):
            p = bd[SQ120[s]]
            if p >= 2 and p <= 5:
                return True
    else:
        for s in range(64):
            p = bd[SQ120[s]]
            if p >= 8 and p <= 11:
                return True
    return False


@fixed((int64[::1], float64[::1]))
def check_time(sinfo, tinfo):
    if sinfo[SI_NODE_CAP] and sinfo[SI_NODES] >= sinfo[SI_NODE_CAP]:
        sinfo[SI_STOP] = 1
        return
    sinfo[SI_CHECK] += 1
    if (sinfo[SI_CHECK] & 255) == 0:
        with objmode(now="f8"):
            now = time.perf_counter()
        if now >= tinfo[0]:
            sinfo[SI_STOP] = 1



@fixed((int8[::1], int32[::1], int32[:, ::1], int64[::1], int32[::1]))
def has_legal_move(bd, st, undo, hs, buf):
    if FAST_LEGAL:
        side=st[ST_SIDE]
        fr=st[ST_KSQ_W] if side==WHITE else st[ST_KSQ_B]
        for k in range(8):
            to=fr+K_OFF[k]; victim=bd[to]
            if victim<0 or PIECE_COLOR[victim]==side or victim==WK or victim==BK: continue
            m=fr|(to<<7)|(F_CAPTURE if victim else 0)
            if make_move(bd,st,undo,hs,m):
                unmake_move(bd,st,undo,m)
                return True
    n = gen_moves(bd, st, buf, False)
    for i in range(n):
        m = buf[i]
        if make_move(bd, st, undo, hs, m):
            unmake_move(bd, st, undo, m)
            return True
    return False

@fixed((int8[::1], int32[:, :, ::1], int64, int16[:, ::1]))
def common_dead_material(bd,acc,ply,w1):
    # Cheap gate from the unchanged evaluator's incremental piece count.
    # Recognize K/K, K+minor/K and same-colour bishop-only four-man positions.
    count=acc[ply,0,w1.shape[1]+15]
    if count>4: return False
    minors=0; knights=0; colour=-1
    for i in range(64):
        p=bd[SQ120[i]]; typ=PIECE_TYPE[p]
        if typ==0 or typ==6: continue
        if typ!=2 and typ!=3: return False
        minors+=1
        if typ==2: knights+=1
        else:
            c=((i//8)+(i%8))&1
            if colour>=0 and colour!=c: return False
            colour=c
    return minors<=1 or knights==0

@fixed((int8[::1], int32[::1], int32[:, ::1], int64[::1], int64))
def legal_checking_move(bd,st,undo,hs,m):
    if not make_move(bd,st,undo,hs,m): return False
    side=st[ST_SIDE]; king=st[ST_KSQ_W] if side==WHITE else st[ST_KSQ_B]
    check=attacked(bd,king,side^1)
    unmake_move(bd,st,undo,m)
    return check


@fixed(int64(int8[::1], int32[::1], int32[:, ::1], int64[::1], int32[:, ::1], int32[:, ::1], int64, int64, int64[::1], float64[::1],
             int64[::1], int32[:, ::1], int32[::1], int32[:, ::1],
             int64, int32[:, ::1], int32[:, ::1], int32[:, :, ::1], int16[:, ::1], float64[::1], int32))
def qsearch(bd, st, undo, hs, mvbuf, scbuf, alpha, beta, sinfo, tinfo, tt, caphist, sbuf, corr,
            mode, tbl_mg, tbl_eg, acc, w1, w2, b2):
    tr = 0
    action = 0
    if sinfo[78] > 0:
        seq = sinfo[79]
        sinfo[79] += 1
        if seq+1 == sinfo[81]:
            action = sinfo[84]
            sinfo[90] += 1
            if action == 1 or action == 7:
                alpha = sinfo[82]
                beta = sinfo[83]
            pass
        if seq < sinfo[78]:
            tr = 25000 + seq*23
            sinfo[tr] = sinfo[80]
            sinfo[80] = seq
            sinfo[tr+1] = st[ST_PLY]
            sinfo[tr+2] = hs[st[ST_HISTLEN]+st[ST_PLY]]
            sinfo[tr+3] = 1
            sinfo[tr+4] = 0
            sinfo[tr+5] = alpha
            sinfo[tr+6] = beta
            sinfo[tr+7] = 0
            sinfo[tr+8] = sinfo[85]
            sinfo[tr+9] = sinfo[86]
            sinfo[tr+10] = sinfo[87]
            sinfo[tr+11] = sinfo[88]
            sinfo[tr+12] = sinfo[SI_NODES]
    sinfo[SI_NODES] += 1
    check_time(sinfo, tinfo)
    if sinfo[SI_STOP]:
        rv = 0
        if tr:
            sinfo[tr+13] = sinfo[SI_NODES]
            sinfo[tr+14] = rv
            sinfo[tr+15] = 0
            sinfo[tr+22] = sinfo[79]
            sinfo[80] = sinfo[tr]
        return rv
    ply = st[ST_PLY]
    if CORRECTIONS and common_dead_material(bd, acc, ply, w1):
        rv = 0
        if tr:
            sinfo[tr+13] = sinfo[SI_NODES]
            sinfo[tr+14] = rv
            sinfo[tr+15] = 0
            sinfo[tr+22] = sinfo[79]
            sinfo[80] = sinfo[tr]
        return rv
    if ply > sinfo[SI_SELDEPTH]:
        sinfo[SI_SELDEPTH] = ply
    if ply >= 120:
        rv = evaluate(bd, st, mode, tbl_mg, tbl_eg, acc, ply, w1, w2, b2)
        if tr:
            sinfo[tr+13] = sinfo[SI_NODES]
            sinfo[tr+14] = rv
            sinfo[tr+15] = 11
            sinfo[tr+22] = sinfo[79]
            sinfo[80] = sinfo[tr]
        return rv
    if st[ST_HALF] >= 100:
        rv = 0
        if tr:
            sinfo[tr+13] = sinfo[SI_NODES]
            sinfo[tr+14] = rv
            sinfo[tr+15] = 0
            sinfo[tr+22] = sinfo[79]
            sinfo[80] = sinfo[tr]
        return rv
    pv_node = beta - alpha > 1 if action != 7 else sinfo[89] != 0
    side = st[ST_SIDE]
    ksq = st[ST_KSQ_W] if side == WHITE else st[ST_KSQ_B]
    incheck = attacked(bd, ksq, side ^ 1)

    key = hs[st[ST_HISTLEN] + ply]
    idx = key & TT_MASK
    tt_hit = tt_match(tt, idx, key)
    tt_move = 0
    tt_score = 0
    tt_flag = 0
    raw = EVAL_NONE
    if tt_hit:
        data = tt[2 * idx + 1]
        tt_move = int(data & 0x1FFFFF)
        tt_score = int((data >> 21) & 0xFFFF) - 32768
        tt_flag = int((data >> 45) & 0x3)
        raw = int(tt_raw(tt, idx))
        if tt_score > MATE_BOUND:
            tt_score -= ply
        elif tt_score < -MATE_BOUND:
            tt_score += ply
        if tr:
            sinfo[tr+16] = tt_move
            sinfo[tr+17] = int((data >> 37) & 255)
            sinfo[tr+18] = tt_score
            sinfo[tr+19] = tt_flag
        if action != 2 and not pv_node:
            if tt_flag == TT_EXACT or (tt_flag == TT_LOWER and tt_score >= beta) or (tt_flag == TT_UPPER and tt_score <= alpha):
                rv = tt_score
                if tr:
                    sinfo[tr+13] = sinfo[SI_NODES]
                    sinfo[tr+14] = rv
                    sinfo[tr+15] = 1
                    sinfo[tr+22] = sinfo[79]
                    sinfo[80] = sinfo[tr]
                return rv

    mv = mvbuf[ply]
    sc = scbuf[ply]
    if incheck:
        stand = -INF
        raw = EVAL_NONE
        n = gen_moves(bd, st, mv, False)
    else:
        if raw == EVAL_NONE:
            raw = evaluate(bd, st, mode, tbl_mg, tbl_eg, acc, ply, w1, w2, b2)
        stand = corrected(corr, side, st[ST_PAWN_KEY], raw)
        if tt_hit and ((tt_flag == TT_LOWER and tt_score > stand) or (tt_flag == TT_UPPER and tt_score < stand) or tt_flag == TT_EXACT):
            stand = tt_score
        if tr:
            sinfo[tr+20] = stand
        if stand >= beta and action != 3:
            if not tt_hit:
                tt_store(tt, key, 0, stand, 0, TT_LOWER, ply, sinfo[SI_GEN], raw)
            rv = stand
            if tr:
                sinfo[tr+13] = sinfo[SI_NODES]
                sinfo[tr+14] = rv
                sinfo[tr+15] = 6
                sinfo[tr+22] = sinfo[79]
                sinfo[80] = sinfo[tr]
            return rv
        if stand > alpha:
            alpha = stand
        n = gen_moves(bd, st, mv, True)
    for i in range(n):
        m = mv[i]
        if m == tt_move:
            sc[i] = SC_TT
        elif m & F_CAPTURE:
            vic = bd[(m & M_TO) >> 7]
            if vic == EMPTY:
                vic = WP
            sc[i] = 1000000 + PIECE_VAL[vic] * 16 - PIECE_TYPE[bd[m & M_FROM]]
            if m & M_PROMO:
                sc[i] += 8000 if ((m & M_PROMO) >> 14) == 5 else -2000000
        elif m & M_PROMO:
            sc[i] = 900000 if ((m & M_PROMO) >> 14) == 5 else -2000000
        else:
            sc[i] = 0
    best = stand
    best_move = 0
    legal = 0
    fut_base = stand + QS_FUTILITY
    for i in range(n):
        m = pick_next(bd, mv, sc, n, i, sbuf)
        if not incheck:
            promo = (m & M_PROMO) >> 14
            if promo != 0 and promo != 5:
                continue
            if (m & F_CAPTURE) and promo == 0:
                vic = bd[(m & M_TO) >> 7]
                gain = PIECE_VAL[vic] if vic != EMPTY else 100
                if fut_base + gain <= alpha:
                    if fut_base + gain > best:
                        best = fut_base + gain
                    continue
            if not see_ge(bd, m, 0, sbuf):
                continue
        elif legal > 0 and best > -MATE_BOUND and not (m & F_CAPTURE) and not (m & M_PROMO):
            # once an evasion is known, quiet evasions are rarely needed in qsearch
            if legal >= 2:
                continue
        if mode >= 1:
            nn_push(bd, st, m, acc, ply, w1)
        if not make_move(bd, st, undo, hs, m):
            continue
        legal += 1
        sinfo[85] = m
        sinfo[86] = 6
        sinfo[87] = legal
        sinfo[88] = 0
        score = -qsearch(bd, st, undo, hs, mvbuf, scbuf, -beta, -alpha, sinfo, tinfo, tt, caphist, sbuf, corr,
                         mode, tbl_mg, tbl_eg, acc, w1, w2, b2)
        unmake_move(bd, st, undo, m)
        if sinfo[SI_STOP]:
            rv = 0
            if tr:
                sinfo[tr+13] = sinfo[SI_NODES]
                sinfo[tr+14] = rv
                sinfo[tr+15] = 0
                sinfo[tr+22] = sinfo[79]
                sinfo[80] = sinfo[tr]
            return rv
        if score > best:
            if tr:
                sinfo[tr+21] = m
            best = score
            if score > alpha:
                best_move = m
                alpha = score
                if alpha >= beta:
                    break
    if incheck and legal == 0:
        rv = -MATE + ply
        if tr:
            sinfo[tr+13] = sinfo[SI_NODES]
            sinfo[tr+14] = rv
            sinfo[tr+15] = 8
            sinfo[tr+22] = sinfo[79]
            sinfo[80] = sinfo[tr]
        return rv
    flag = TT_LOWER if best >= beta else TT_UPPER
    tt_store(tt, key, best_move, best, 0, flag, ply, sinfo[SI_GEN], raw)
    rv = best
    if tr:
        sinfo[tr+13] = sinfo[SI_NODES]
        sinfo[tr+14] = rv
        sinfo[tr+15] = 7
        sinfo[tr+22] = sinfo[79]
        sinfo[80] = sinfo[tr]
    return rv


@fixed(int64(int8[::1], int32[::1], int32[:, ::1], int64[::1], int32[:, ::1], int32[:, ::1], int64, int64, int64, int64[::1], float64[::1],
             int64[::1], int32[:, ::1], int32[:, ::1], int16[:, ::1], int32[:, ::1], int32[::1], int64[:, ::1], int32[::1], int32[:, ::1],
             int64, int32[:, ::1], int32[:, ::1], int32[:, :, ::1], int16[:, ::1], float64[::1], int32, boolean, boolean))
def negamax(bd, st, undo, hs, mvbuf, scbuf, depth, alpha, beta, sinfo, tinfo,
            tt, killers, history, cont, caphist, counter, ss, sbuf, corr,
            mode, tbl_mg, tbl_eg, acc, w1, w2, b2, can_null, cut_node):  # noqa: E501
    tr = 0
    action = 0
    if sinfo[78] > 0:
        seq = sinfo[79]
        sinfo[79] += 1
        if seq+1 == sinfo[81]:
            action = sinfo[84]
            sinfo[90] += 1
            if action == 1 or action == 7:
                alpha = sinfo[82]
                beta = sinfo[83]
            if action == 8:
                depth = sinfo[82]
        if seq < sinfo[78]:
            tr = 25000 + seq*23
            sinfo[tr] = sinfo[80]
            sinfo[80] = seq
            sinfo[tr+1] = st[ST_PLY]
            sinfo[tr+2] = hs[st[ST_HISTLEN]+st[ST_PLY]]
            sinfo[tr+3] = 0
            sinfo[tr+4] = depth
            sinfo[tr+5] = alpha
            sinfo[tr+6] = beta
            sinfo[tr+7] = cut_node
            sinfo[tr+8] = sinfo[85]
            sinfo[tr+9] = sinfo[86]
            sinfo[tr+10] = sinfo[87]
            sinfo[tr+11] = sinfo[88]
            sinfo[tr+12] = sinfo[SI_NODES]
    ply = st[ST_PLY]
    if CORRECTIONS and common_dead_material(bd, acc, ply, w1):
        rv = 0
        if tr:
            sinfo[tr+13] = sinfo[SI_NODES]
            sinfo[tr+14] = rv
            sinfo[tr+15] = 0
            sinfo[tr+22] = sinfo[79]
            sinfo[80] = sinfo[tr]
        return rv
    hl = st[ST_HISTLEN]
    is_root = ply == 0
    active = sinfo[69] != 0
    pv_node = beta - alpha > 1 if action != 7 else sinfo[89] != 0
    row = ply + SS_OFF
    excluded = ss[row, SS_EXCL]
    emit = (is_root and not active) or (active and ply == 1 and excluded == 0 and sinfo[70] == 1)

    side = st[ST_SIDE]
    if not is_root:
        if st[ST_HALF] >= 100 or is_repetition(hs, hl, ply, st[ST_HALF]):
            k = st[ST_KSQ_W] if side == WHITE else st[ST_KSQ_B]
            if attacked(bd, k, side ^ 1) and not has_legal_move(bd, st, undo, hs, mvbuf[ply]):
                rv = -MATE + ply
                if tr:
                    sinfo[tr+13] = sinfo[SI_NODES]
                    sinfo[tr+14] = rv
                    sinfo[tr+15] = 8
                    sinfo[tr+22] = sinfo[79]
                    sinfo[80] = sinfo[tr]
                return rv
            rv = 0
            if tr:
                sinfo[tr+13] = sinfo[SI_NODES]
                sinfo[tr+14] = rv
                sinfo[tr+15] = 0
                sinfo[tr+22] = sinfo[79]
                sinfo[80] = sinfo[tr]
            return rv
        if ply >= 120:
            rv = evaluate(bd, st, mode, tbl_mg, tbl_eg, acc, ply, w1, w2, b2)
            if tr:
                sinfo[tr+13] = sinfo[SI_NODES]
                sinfo[tr+14] = rv
                sinfo[tr+15] = 11
                sinfo[tr+22] = sinfo[79]
                sinfo[80] = sinfo[tr]
            return rv
        # mate distance pruning
        a = -MATE + ply
        if a > alpha:
            alpha = a
        b = MATE - ply - 1
        if b < beta:
            beta = b
        if alpha >= beta:
            rv = alpha
            if tr:
                sinfo[tr+13] = sinfo[SI_NODES]
                sinfo[tr+14] = rv
                sinfo[tr+15] = 9
                sinfo[tr+22] = sinfo[79]
                sinfo[80] = sinfo[tr]
            return rv

    ksq = st[ST_KSQ_W] if side == WHITE else st[ST_KSQ_B]
    incheck = attacked(bd, ksq, side ^ 1)
    if incheck:
        depth += 1
    # Runtime booleans (not literals): numba would otherwise specialise the recursive call
    # on Literal[bool](True/False) and compile this function several times at import.
    yes = ply >= 0
    no = ply < 0

    if depth <= 0:
        if ply == 1 and sinfo[SI_W_MOVE] and hs[hl + ply] == sinfo[SI_W_KEY]:
            sinfo[SI_W_QS] += 1
        sinfo[85] = 0
        sinfo[86] = 7
        sinfo[87] = 0
        sinfo[88] = 0
        rv = qsearch(bd, st, undo, hs, mvbuf, scbuf, alpha, beta, sinfo, tinfo, tt, caphist, sbuf, corr,
                       mode, tbl_mg, tbl_eg, acc, w1, w2, b2)
        if tr:
            sinfo[tr+13] = sinfo[SI_NODES]
            sinfo[tr+14] = rv
            sinfo[tr+15] = 10
            sinfo[tr+22] = sinfo[79]
            sinfo[80] = sinfo[tr]
        return rv

    sinfo[SI_NODES] += 1
    check_time(sinfo, tinfo)
    if sinfo[SI_STOP]:
        rv = 0
        if tr:
            sinfo[tr+13] = sinfo[SI_NODES]
            sinfo[tr+14] = rv
            sinfo[tr+15] = 0
            sinfo[tr+22] = sinfo[79]
            sinfo[80] = sinfo[tr]
        return rv
    if ply > sinfo[SI_SELDEPTH]:
        sinfo[SI_SELDEPTH] = ply

    # transposition table
    key = hs[hl + ply]
    watched = ply == 1 and excluded == 0 and sinfo[SI_W_MOVE] != 0 and key == sinfo[SI_W_KEY]
    if watched:
        sinfo[SI_W_MAIN] += 1
    idx = key & TT_MASK
    tt_move = 0
    tt_hit = False
    tt_score = 0
    tt_flag = 0
    tt_depth = -1
    raw = EVAL_NONE
    pkey = np.int64(0)
    if excluded == 0 and tt_match(tt, idx, key):
        data = tt[2 * idx + 1]
        tt_move = int(data & 0x1FFFFF)
        tt_score = int((data >> 21) & 0xFFFF) - 32768
        tt_depth = int((data >> 37) & 0xFF)
        tt_flag = int((data >> 45) & 0x3)
        raw = int(tt_raw(tt, idx))
        tt_hit = True
        if tt_score > MATE_BOUND:
            tt_score -= ply
        elif tt_score < -MATE_BOUND:
            tt_score += ply
        if not active and ply == 1 and excluded == 0:
            loc = 128 + 32 * sinfo[65]
            sinfo[loc+17] = tt_move
            sinfo[loc+18] = tt_depth
            sinfo[loc+19] = tt_score
            sinfo[loc+20] = tt_flag
        if tr:
            sinfo[tr+16] = tt_move
            sinfo[tr+17] = int((data >> 37) & 255)
            sinfo[tr+18] = tt_score
            sinfo[tr+19] = tt_flag
        if action != 2 and not pv_node and tt_depth >= depth:
            if tt_flag == TT_EXACT or (tt_flag == TT_LOWER and tt_score >= beta) or (tt_flag == TT_UPPER and tt_score <= alpha):
                if watched:
                    sinfo[SI_W_TT] += 1
                if not active and ply == 1 and excluded == 0:
                    sinfo[128 + 32 * sinfo[65] + 15] = tt_move
                    sinfo[128 + 32 * sinfo[65] + 16] = 2
                rv = tt_score
                if tr:
                    sinfo[tr+13] = sinfo[SI_NODES]
                    sinfo[tr+14] = rv
                    sinfo[tr+15] = 1
                    sinfo[tr+22] = sinfo[79]
                    sinfo[80] = sinfo[tr]
                return rv

    # static evaluation (raw net output kept on the stack for the improving heuristic)
    if incheck:
        raw = EVAL_NONE
        static_eval = -INF
        ss[row, SS_EVAL] = EVAL_NONE
    elif excluded != 0:
        static_eval = ss[row, SS_EVAL]
    else:
        if raw == EVAL_NONE:
            raw = evaluate(bd, st, mode, tbl_mg, tbl_eg, acc, ply, w1, w2, b2)
        pkey = st[ST_PAWN_KEY]
        static_eval = corrected(corr, side, pkey, raw)
        ss[row, SS_EVAL] = static_eval
        if tt_hit:
            # use the table score as a better static estimate when its bound allows it
            if (tt_flag == TT_LOWER and tt_score > static_eval) or (tt_flag == TT_UPPER and tt_score < static_eval) or tt_flag == TT_EXACT:
                static_eval = tt_score
    if tr:
        sinfo[tr+20] = static_eval
    improving = False
    if not incheck and ply >= 2:
        prev = ss[row - 2, SS_EVAL]
        if prev == EVAL_NONE and ply >= 4:
            prev = ss[row - 4, SS_EVAL]
        improving = prev == EVAL_NONE or ss[row, SS_EVAL] > prev
    # grandchildren start without killers; children keep those found under cousin nodes
    killers[ply + 2, 0] = 0
    killers[ply + 2, 1] = 0

    do_null = False
    if not pv_node and not incheck and excluded == 0:
        # reverse futility pruning
        if action != 3 and depth <= RFP_DEPTH and static_eval - (RFP_MARGIN * depth - (RFP_IMPROVING if improving else 0)) >= beta and static_eval < MATE_BOUND:
            if not active and ply == 1 and excluded == 0:
                sinfo[128 + 32 * sinfo[65] + 15] = 0
                sinfo[128 + 32 * sinfo[65] + 16] = 3
            rv = static_eval
            if tr:
                sinfo[tr+13] = sinfo[SI_NODES]
                sinfo[tr+14] = rv
                sinfo[tr+15] = 2
                sinfo[tr+22] = sinfo[79]
                sinfo[80] = sinfo[tr]
            return rv
        do_null = (action != 4 and can_null and depth >= 3 and static_eval >= beta and ss[row, SS_EVAL] >= beta - 20 * depth + 180
                   and has_non_pawn(bd, side))
    null_depth = depth

    # internal iterative reduction: no hash move on a deep node -> reduce
    if action != 6 and tt_move == 0 and depth >= IIR_DEPTH and excluded == 0:
        depth -= 1

    if not active and ply == 1 and excluded == 0:
        sinfo[128 + 32 * sinfo[65] + 21] = depth
    se_ok = (action != 5 and not is_root and depth >= SE_DEPTH and tt_move != 0 and excluded == 0 and (tt_flag == TT_LOWER or tt_flag == TT_EXACT)
             and tt_depth >= depth - 3 and abs(tt_score) < MATE_BOUND)

    # Auxiliary searches through one recursive call site (numba compile time grows with
    # every call site): 1 = null move, 2 = null-move verification at high depth,
    # 3 = singular extension test for the hash move.
    tt_ext = 0
    aux = 1 if do_null else (3 if se_ok else 0)
    r = 0
    null_score = 0
    se_beta = 0
    while aux != 0:
        a_depth = 0
        a_alpha = 0
        a_beta = 0
        a_cut = no
        if aux == 1:
            r = NMP_BASE + null_depth // NMP_DEPTH_DIV + min(3, (static_eval - beta) // NMP_EVAL_DIV)
            ss[row, SS_PT] = -1
            make_null(bd, st, undo, hs)
            if mode >= 1:
                h = w1.shape[1]
                for s2 in range(2):
                    acc[ply + 1, s2, h] = 0
                    acc[ply + 1, s2, h + 1] = acc[ply, s2, h + 1]
                    acc[ply + 1, s2, h + 2] = 0
                    acc[ply + 1, s2, h + 3] = 0
                for k in range(12, 16):
                    acc[ply + 1, 0, h + k] = acc[ply, 0, h + k]
                acc[ply + 1, 1, h + 12] = acc[ply, 1, h + 12]
                acc[ply + 1, 1, h + 13] = acc[ply, 1, h + 13]
            ss[row + 1, SS_DEXT] = ss[row, SS_DEXT]
            a_depth = null_depth - 1 - r
            a_alpha = -beta
            a_beta = -beta + 1
            a_cut = not cut_node
        elif aux == 2:
            a_depth = null_depth - 1 - r
            a_alpha = beta - 1
            a_beta = beta
        else:
            se_beta = tt_score - SE_MARGIN * depth
            ss[row, SS_EXCL] = tt_move
            a_depth = (depth - 1) // 2
            a_alpha = se_beta - 1
            a_beta = se_beta
            a_cut = cut_node
        sinfo[85] = 0
        sinfo[86] = 2+aux
        sinfo[87] = 0
        sinfo[88] = 0
        v = negamax(bd, st, undo, hs, mvbuf, scbuf, a_depth, a_alpha, a_beta, sinfo, tinfo,
                    tt, killers, history, cont, caphist, counter, ss, sbuf, corr,
                    mode, tbl_mg, tbl_eg, acc, w1, w2, b2, no, a_cut)
        if aux == 1:
            unmake_null(st, undo)
            if sinfo[SI_STOP]:
                rv = 0
                if tr:
                    sinfo[tr+13] = sinfo[SI_NODES]
                    sinfo[tr+14] = rv
                    sinfo[tr+15] = 0
                    sinfo[tr+22] = sinfo[79]
                    sinfo[80] = sinfo[tr]
                return rv
            v = -v
            if v >= beta:
                if v > MATE_BOUND:
                    v = beta
                if null_depth < NMP_VERIFY_DEPTH:
                    if not active and ply == 1 and excluded == 0:
                        sinfo[128 + 32 * sinfo[65] + 15] = 0
                        sinfo[128 + 32 * sinfo[65] + 16] = 4
                    rv = v
                    if tr:
                        sinfo[tr+13] = sinfo[SI_NODES]
                        sinfo[tr+14] = rv
                        sinfo[tr+15] = 3
                        sinfo[tr+22] = sinfo[79]
                        sinfo[80] = sinfo[tr]
                    return rv
                null_score = v
                aux = 2
            else:
                aux = 3 if se_ok else 0
        elif aux == 2:
            if sinfo[SI_STOP]:
                rv = 0
                if tr:
                    sinfo[tr+13] = sinfo[SI_NODES]
                    sinfo[tr+14] = rv
                    sinfo[tr+15] = 0
                    sinfo[tr+22] = sinfo[79]
                    sinfo[80] = sinfo[tr]
                return rv
            if v >= beta:
                if not active and ply == 1 and excluded == 0:
                    sinfo[128 + 32 * sinfo[65] + 15] = 0
                    sinfo[128 + 32 * sinfo[65] + 16] = 5
                rv = null_score
                if tr:
                    sinfo[tr+13] = sinfo[SI_NODES]
                    sinfo[tr+14] = rv
                    sinfo[tr+15] = 4
                    sinfo[tr+22] = sinfo[79]
                    sinfo[80] = sinfo[tr]
                return rv
            aux = 3 if se_ok else 0
        else:
            ss[row, SS_EXCL] = 0
            if sinfo[SI_STOP]:
                rv = 0
                if tr:
                    sinfo[tr+13] = sinfo[SI_NODES]
                    sinfo[tr+14] = rv
                    sinfo[tr+15] = 0
                    sinfo[tr+22] = sinfo[79]
                    sinfo[80] = sinfo[tr]
                return rv
            if v < se_beta:
                tt_ext = 1
                if not pv_node and v < se_beta - SE_DOUBLE_MARGIN and ss[row, SS_DEXT] <= 6:
                    tt_ext = 2
            elif se_beta >= beta:
                sinfo[100+int(pv_node)] += 1
                this_mc = hs[st[ST_HISTLEN]+ply] == sinfo[96] and sinfo[99] == 0
                if this_mc:
                    sinfo[99] = sinfo[SI_NODES]
                    sinfo[105] = depth
                    sinfo[106] = se_beta
                    sinfo[107] = beta
                if (pv_node and sinfo[91] & 2) or (this_mc and sinfo[92] & 2):
                    sinfo[97] += 1
                else:
                    if not active and ply == 1 and excluded == 0:
                        sinfo[128 + 32 * sinfo[65] + 15] = tt_move
                        sinfo[128 + 32 * sinfo[65] + 16] = 6
                    rv = se_beta
                    if tr:
                        sinfo[tr+13] = sinfo[SI_NODES]
                        sinfo[tr+14] = rv
                        sinfo[tr+15] = 5
                        sinfo[tr+22] = sinfo[79]
                        sinfo[80] = sinfo[tr]
                    return rv
            elif tt_score >= beta:
                sinfo[102+int(pv_node)] += 1
                this_neg = hs[st[ST_HISTLEN]+ply] == sinfo[95] and sinfo[98] == 0
                if this_neg:
                    sinfo[98] = sinfo[SI_NODES]
                    sinfo[108] = depth
                if (pv_node and sinfo[91] & 1) or (this_neg and sinfo[92] & 1):
                    sinfo[94] += 1
                else:
                    tt_ext = -1
            aux = 0

    prev_pt = ss[row - 1, SS_PT] if ply >= 1 else -1
    prev2_pt = ss[row - 2, SS_PT] if ply >= 2 else -1
    counter_move = counter[prev_pt] if prev_pt >= 0 else 0
    tt_noisy = tt_move != 0 and ((tt_move & F_CAPTURE) != 0 or (tt_move & M_PROMO) != 0)

    mv = mvbuf[ply]
    sc = scbuf[ply]
    n = gen_moves(bd, st, mv, False)
    score_moves(bd, mv, sc, n, tt_move, killers, history, cont, caphist, ply, prev_pt, prev2_pt, counter_move)
    if watched:
        sinfo[SI_W_LIST] += 1
        for wi in range(n):
            if mv[wi] != sinfo[SI_W_MOVE]:
                continue
            if depth >= sinfo[SI_W_TRACE_DEPTH]:
                rank = 1
                score_before = sc[wi]
                for wj in range(n):
                    if sc[wj] > score_before or (sc[wj] == score_before and wj < wi):
                        rank += 1
                sinfo[SI_W_SCORE_RANK] = rank
                sinfo[SI_W_SCORE] = score_before
                sinfo[SI_W_TRACE_DEPTH] = depth
                sinfo[SI_W_HASH_MOVE] = int(mv[wi] == tt_move)
                sinfo[SI_W_STAND] = static_eval
                sinfo[SI_W_CUT] = int(cut_node)
                sinfo[SI_W_PV] = int(pv_node)
                sinfo[SI_W_SEE] = int(see_ge(bd, mv[wi], 0, sbuf))
            if sinfo[SI_W_PROMOTE] == 1:
                sc[wi] = SC_TT + 1
            break

    best = -INF
    best_move = 0
    alpha_orig = alpha
    legal = 0
    quiet_legal = 0
    prior_caps = 0
    lmp_limit = (LMP_BASE + depth * depth) // (1 if improving else 2)

    for i in range(n):
        m = pick_next(bd, mv, sc, n, i, sbuf)
        move_score = sc[i]
        sc[i] = SC_SKIPPED
        watch_move = watched and m == sinfo[SI_W_MOVE]
        if watch_move:
            sinfo[SI_W_PICKED] += 1
        if m == excluded or (is_root and sinfo[SI_FORCE_ROOT] and m != sinfo[SI_FORCE_ROOT]):
            continue
        fr = m & M_FROM
        to = (m & M_TO) >> 7
        p = bd[fr]
        is_capture = (m & F_CAPTURE) != 0
        is_quiet = not is_capture and (m & M_PROMO) == 0
        pt = p * 120 + to
        hscore = 0
        if is_quiet:
            hscore = history[side, fr * 120 + to]
            if prev_pt >= 0:
                hscore += cont[prev_pt, pt]
            if prev2_pt >= 0:
                hscore += cont[prev2_pt, pt]

        displaced = False
        # move-count, futility, history and SEE pruning
        if not is_root and legal > 0 and best > -MATE_BOUND:
            if is_quiet:
                lmr_d = depth - 1 - LMR[min(depth, 63), min(legal + 1, 63)]
                if lmr_d < 0:
                    lmr_d = 0
                if depth <= 8 and legal >= lmp_limit:
                    sinfo[SI_W_TOTAL_LMP] += 1
                    if watch_move:
                        sinfo[SI_W_REPLY_LMP] += 1
                    if quiet_legal >= lmp_limit:
                        continue
                    displaced = True
                    sinfo[SI_W_DISPLACED] += 1
                    if quiet_legal == 0:
                        sinfo[SI_W_FIRST_QUIET] += 1
                    if watch_move:
                        sinfo[SI_W_REPLY_DISPLACED] += 1
                if not incheck and lmr_d <= 8 and static_eval + FUT_BASE + FUT_MULT * lmr_d <= alpha:
                    continue
                if lmr_d <= 4 and hscore < -HIST_PRUNE * depth:
                    continue
                if lmr_d <= 8 and not see_ge(bd, m, -SEE_QUIET * lmr_d * lmr_d, sbuf):
                    continue
                if displaced:
                    sinfo[SI_W_SURVIVE] += 1
                    if quiet_legal == 0:
                        sinfo[SI_W_FIRST_SURVIVE] += 1
                    if watch_move:
                        sinfo[SI_W_REPLY_SURVIVE] += 1
                    if sinfo[SI_W_PROMOTE] != 4:
                        continue
            elif depth <= 8 and move_score < SC_GOOD_CAP and not see_ge(bd, m, -SEE_CAPTURE * depth, sbuf):
                continue

        if mode >= 1:
            nn_push(bd, st, m, acc, ply, w1)
        if not make_move(bd, st, undo, hs, m):
            continue
        if is_root:
            if sinfo[SI_AVOID_REVISIT] and is_revisit(hs, st[ST_HISTLEN], ply + 1, st[ST_HALF]):
                unmake_move(bd, st, undo, m)
                continue
            sinfo[SI_ROOT_DEPTH] = legal + 1
        root_n0 = sinfo[SI_NODES]
        legal += 1
        if is_quiet:
            quiet_legal += 1
        if displaced:
            sinfo[SI_W_ADMITTED] += 1
        sc[i] = SC_TRIED
        ss[row, SS_PT] = pt
        nksq = st[ST_KSQ_W] if st[ST_SIDE] == WHITE else st[ST_KSQ_B]
        gives_check = attacked(bd, nksq, side)
        ext = tt_ext if m == tt_move else 0
        new_depth = depth - 1 + ext
        ss[row + 1, SS_DEXT] = ss[row, SS_DEXT] + (1 if ext >= 2 else 0)
        red = 0
        if legal > 1 and depth >= 3 and (is_quiet or move_score < SC_GOOD_CAP):
            red = LMR[min(depth, 63), min(legal, 63)]
            if is_quiet:
                red -= hscore // LMR_HIST_DIV
                if move_score >= SC_COUNTER:
                    red -= 1
            else:
                red = red // 2
            if pv_node:
                red -= 1
            if not improving:
                red += 1
            if cut_node:
                red += 1
            if gives_check:
                red -= 1
            if tt_noisy:
                red += 1
            if red < 0:
                red = 0
            if red > new_depth - 1:
                red = max(0, new_depth - 1)
        alternate = is_root and m == sinfo[SI_W_ALT]
        if alternate and depth >= sinfo[SI_W_ALT_DEPTH]:
            sinfo[SI_W_ALT_DEPTH] = depth
            sinfo[SI_W_ALT_RED] = red
            sinfo[SI_W_ALT_RANK] = legal
            sinfo[SI_W_ALT_PRIOR_CAP] = prior_caps
        if alternate and sinfo[SI_W_PROMOTE] == 5:
            red = 0
        if watch_move and depth >= sinfo[SI_W_PICK_DEPTH]:
            sinfo[SI_W_REPLY_PRIOR_CAP] = prior_caps
            sinfo[SI_W_LEGAL_RANK] = legal
            sinfo[SI_W_PICK_DEPTH] = depth
            sinfo[SI_W_HISTORY] = hscore
            sinfo[SI_W_REDUCTION] = red
        if watch_move and sinfo[SI_W_PROMOTE] == 2:
            red = 0
        if ply == 1 and pv_node and is_quiet and not incheck and red > 2 and sinfo[SI_W_PROMOTE] == 3:
            red = 2
            sinfo[SI_W_POLICY_COUNT] += 1
        if is_capture:
            prior_caps += 1
        # PVS with LMR. Stage 0: reduced null window, 1: full-depth null window,
        # 2: full window. A single recursive call site keeps numba compile time down.
        if legal == 1:
            stage = 2
        elif red > 0:
            stage = 0
        else:
            stage = 1
        if watch_move:
            sinfo[SI_W_SEARCHED] += 1
            sinfo[SI_W_DEPTH] = depth
            sinfo[SI_W_ALPHA] = alpha
            sinfo[SI_W_BETA] = beta
        score = 0
        while True:
            c_depth = new_depth
            c_alpha = -alpha - 1
            c_beta = -alpha
            c_cut = yes
            if stage == 0:
                c_depth = new_depth - red
            elif stage == 1:
                c_cut = not cut_node
            else:
                c_alpha = -beta
                c_cut = (not pv_node) and (not cut_node) and legal == 1
            if watch_move:
                if stage == 0:
                    sinfo[SI_W_REDUCED] += 1
                else:
                    sinfo[SI_W_FULL] += 1
                    sinfo[SI_W_FULL_DEPTH] = max(sinfo[SI_W_FULL_DEPTH], c_depth)
            # Record the selected level.
            slot = 128 + 32 * sinfo[65]
            if active and is_root:
                sinfo[70] += 1
            probe = emit and sinfo[66] == sinfo[65] + 1
            if emit:
                if sinfo[65] >= 768:
                    sinfo[SI_STOP] = 1
                    rv = 0
                    if tr:
                        sinfo[tr+13] = sinfo[SI_NODES]
                        sinfo[tr+14] = rv
                        sinfo[tr+15] = 0
                        sinfo[tr+22] = sinfo[79]
                        sinfo[80] = sinfo[tr]
                    return rv
                if probe:
                    variant = sinfo[67]
                    if variant == 1 or variant == 3 or variant == 4:
                        c_depth = new_depth
                    if variant >= 6:
                        c_depth = new_depth
                        c_alpha = -beta
                        c_beta = -alpha
                        c_cut = no
                    elif variant >= 2:
                        c_alpha = -INF
                        c_beta = INF
                        if variant != 4:
                            c_cut = no
                sinfo[slot + 0] = m
                sinfo[slot + 1] = legal
                sinfo[slot + 2] = depth
                sinfo[slot + 3] = stage
                sinfo[slot + 4] = red
                sinfo[slot + 5] = alpha
                sinfo[slot + 6] = beta
                sinfo[slot + 7] = new_depth
                sinfo[slot + 8] = c_depth
                sinfo[slot + 9] = -c_beta
                sinfo[slot + 10] = -c_alpha
                sinfo[slot + 11] = c_cut
                sinfo[slot + 12] = sinfo[SI_NODES]
                sinfo[slot + 22] = best_move if active else sinfo[SI_ROOT_BEST]
                sinfo[slot + 23] = hscore
                sinfo[slot + 24] = move_score
                if probe and sinfo[73]:
                    sinfo[74] = 1
                    rv = 0
                    if tr:
                        sinfo[tr+13] = sinfo[SI_NODES]
                        sinfo[tr+14] = rv
                        sinfo[tr+15] = 0
                        sinfo[tr+22] = sinfo[79]
                        sinfo[80] = sinfo[tr]
                    return rv
            sinfo[85] = m
            sinfo[86] = stage
            sinfo[87] = legal
            sinfo[88] = red
            score = -negamax(bd, st, undo, hs, mvbuf, scbuf, c_depth, c_alpha, c_beta, sinfo, tinfo,
                             tt, killers, history, cont, caphist, counter, ss, sbuf, corr,
                             mode, tbl_mg, tbl_eg, acc, w1, w2, b2, yes, c_cut)
            if sinfo[74]:
                rv = 0
                if tr:
                    sinfo[tr+13] = sinfo[SI_NODES]
                    sinfo[tr+14] = rv
                    sinfo[tr+15] = 0
                    sinfo[tr+22] = sinfo[79]
                    sinfo[80] = sinfo[tr]
                return rv
            if active and is_root and sinfo[70] == 1 and not sinfo[SI_STOP]:
                sinfo[71] = score
                sinfo[72] = sinfo[SI_NODES]
            if emit:
                sinfo[slot + 13] = sinfo[SI_NODES]
                sinfo[slot + 14] = score
                sinfo[65] += 1
                if probe and not sinfo[SI_STOP]:
                    sinfo[68] = 1
                    if sinfo[67] == 9:
                        break
                    sinfo[SI_STOP] = 1
            if not sinfo[SI_STOP]:
                if alternate and stage != 0:
                    sinfo[SI_W_ALT_FULL] = max(sinfo[SI_W_ALT_FULL], c_depth)
                if stage == 0 and score <= alpha:
                    if alternate:
                        sinfo[SI_W_ALT_FAILLOW] += 1
                        sinfo[SI_W_ALT_MARGIN] = alpha - score
                    if watch_move:
                        sinfo[SI_W_REPLY_FAILLOW] += 1
                        sinfo[SI_W_REPLY_MARGIN] = alpha - score
            if watch_move:
                sinfo[SI_W_RESULT] = score
            if sinfo[SI_STOP] or score <= alpha:
                break
            if stage == 0:
                stage = 1
            elif stage == 1 and pv_node and score < beta:
                stage = 2
            else:
                break
        unmake_move(bd, st, undo, m)
        if sinfo[SI_STOP]:
            rv = 0
            if tr:
                sinfo[tr+13] = sinfo[SI_NODES]
                sinfo[tr+14] = rv
                sinfo[tr+15] = 0
                sinfo[tr+22] = sinfo[79]
                sinfo[80] = sinfo[tr]
            return rv
        if displaced and score > alpha:
            sinfo[SI_W_RAISED] += 1
            if score >= beta:
                sinfo[SI_W_CUTOFF] += 1
        if score > best:
            if tr:
                sinfo[tr+21] = m
            best = score
            if score > alpha:
                best_move = m
                alpha = score
                if is_root:
                    sinfo[SI_ROOT_BEST] = m
                    sinfo[SI_ROOT_SCORE] = score
                    sinfo[SI_BEST_NODES] = sinfo[SI_NODES] - root_n0
                if alpha >= beta:
                    bonus = min(HIST_BONUS_MULT * depth - HIST_BONUS_SUB, HIST_BONUS_MAX)
                    if bonus < 50:
                        bonus = 50
                    if is_quiet:
                        if killers[ply, 0] != m:
                            killers[ply, 1] = killers[ply, 0]
                            killers[ply, 0] = m
                        if prev_pt >= 0:
                            counter[prev_pt] = m
                        hist_update(history, side, fr * 120 + to, bonus)
                        if prev_pt >= 0:
                            hist_update(cont, prev_pt, pt, bonus)
                        if prev2_pt >= 0:
                            hist_update(cont, prev2_pt, pt, bonus)
                    else:
                        vic = bd[to]
                        if vic == EMPTY:
                            vic = WP
                        hist_update(caphist, pt, vic, bonus)
                    # penalise the moves searched before this one
                    for j in range(i):
                        if sc[j] != SC_TRIED:
                            continue
                        pm = mv[j]
                        pfr = pm & M_FROM
                        pto = (pm & M_TO) >> 7
                        pp = bd[pfr]
                        ppt = pp * 120 + pto
                        if (pm & F_CAPTURE) != 0:
                            pv_ = bd[pto]
                            if pv_ == EMPTY:
                                pv_ = WP
                            hist_update(caphist, ppt, pv_, -bonus)
                        elif is_quiet and (pm & M_PROMO) == 0:
                            hist_update(history, side, pfr * 120 + pto, -bonus)
                            if prev_pt >= 0:
                                hist_update(cont, prev_pt, ppt, -bonus)
                            if prev2_pt >= 0:
                                hist_update(cont, prev2_pt, ppt, -bonus)
                    break

    if legal == 0:
        if excluded != 0:
            rv = alpha
            if tr:
                sinfo[tr+13] = sinfo[SI_NODES]
                sinfo[tr+14] = rv
                sinfo[tr+15] = 9
                sinfo[tr+22] = sinfo[79]
                sinfo[80] = sinfo[tr]
            return rv
        if incheck:
            rv = -MATE + ply
            if tr:
                sinfo[tr+13] = sinfo[SI_NODES]
                sinfo[tr+14] = rv
                sinfo[tr+15] = 8
                sinfo[tr+22] = sinfo[79]
                sinfo[80] = sinfo[tr]
            return rv
        rv = -sinfo[SI_CONTEMPT] if side == sinfo[SI_ROOT_SIDE] else sinfo[SI_CONTEMPT]
        if tr:
            sinfo[tr+13] = sinfo[SI_NODES]
            sinfo[tr+14] = rv
            sinfo[tr+15] = 12
            sinfo[tr+22] = sinfo[79]
            sinfo[80] = sinfo[tr]
        return rv

    if excluded == 0:
        flag = TT_EXACT if best > alpha_orig and best < beta else (TT_LOWER if best >= beta else TT_UPPER)
        tt_store(tt, key, best_move, best, depth, flag, ply, sinfo[SI_GEN], raw)
        if (not incheck and raw != EVAL_NONE and abs(best) < MATE_BOUND
                and (best_move == 0 or ((best_move & F_CAPTURE) == 0 and (best_move & M_PROMO) == 0))
                and not (flag == TT_LOWER and best <= static_eval) and not (flag == TT_UPPER and best >= static_eval)):
            corr_update(corr, side, pkey, best - raw, depth)
    if not active and ply == 1 and excluded == 0:
        sinfo[128 + 32 * sinfo[65] + 15] = best_move
        sinfo[128 + 32 * sinfo[65] + 16] = 1
    rv = best
    if tr:
        sinfo[tr+13] = sinfo[SI_NODES]
        sinfo[tr+14] = rv
        sinfo[tr+15] = 7
        sinfo[tr+22] = sinfo[79]
        sinfo[80] = sinfo[tr]
    return rv



def find_pv(bd, st, undo, hs, tt, max_len=12):
    """Walk the TT to extract the principal variation (for logging)."""
    from zboard import move_to_uci
    pv = []
    mvbuf = np.zeros(256, dtype=np.int32)
    made = []
    for _ in range(max_len):
        key = hs[st[ST_HISTLEN] + st[ST_PLY]]
        idx = key & TT_MASK
        if not tt_match(tt, idx, key):
            break
        m = int(tt[2 * idx + 1] & 0x1FFFFF)
        if m == 0:
            break
        n = gen_moves(bd, st, mvbuf, False)
        if m not in set(int(x) for x in mvbuf[:n]):
            break
        if not make_move(bd, st, undo, hs, m):
            break
        made.append(m)
        pv.append(move_to_uci(m))
    for m in reversed(made):
        unmake_move(bd, st, undo, m)
    return pv

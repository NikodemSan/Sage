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
from llvmlite import ir
from numba.extending import intrinsic
from numba import void, uint64, int8, int16, int32, int64, float64, boolean, njit, objmode

from zboard import (
    BIT,
    COLOUR,
    TYPE,
    PAWNS,
    FIRST_PAWN,
    JUMPS,
    STEPS,
    DIAG,
    ORTH,
    BETWEEN,
    PRIORITY,
    WB,
    WR,
    WQ,
    lowest_set_bit,
    fixed,
    BK,
    BP,
    EMPTY,
    OFF,
    F_CAPTURE,
    F_CASTLE,
    F_EP,
    M_FROM,
    M_PROMO,
    M_TO,
    PIECE_TYPE,
    PIECE_VAL,
    SQ120,
    ST_HALF,
    ST_HISTLEN,
    ST_KSQ_B,
    ST_KSQ_W,
    ST_PLY,
    ST_SIDE,
    WHITE,
    WK,
    WN,
    WP,
    attacked,
    gen_moves,
    PAWN_KEY_MASK,
    ST_PAWN_KEY,
    make_move,
    make_null,
    unmake_move,
    unmake_null,
    K_OFF,
    N_OFF,
    PIECE_COLOR,
    SQ64,
    Z_PIECE,
)
from zeval import evaluate_net, nn_commit, sets

MATE = 30000
MATE_BOUND = 29000
INF = 32000
DRAW = 0
EVAL_NONE = -32001
STAGED_TT = False
FAST_LEGAL = os.environ.get("SAGE_STAGE3_FAST_LEGAL", "1") == "1"
CORRECTIONS = os.environ.get("SAGE_STAGE3_CORRECTIONS", "1") == "1"

TT_EXACT, TT_LOWER, TT_UPPER = 1, 2, 3

# sinfo layout
(
    SI_NODES,
    SI_STOP,
    SI_CHECK,
    SI_ROOT_BEST,
    SI_ROOT_SCORE,
    SI_GEN,
    SI_SELDEPTH,
    SI_ROOT_DEPTH,
    SI_ROOT_SIDE,
    SI_CONTEMPT,
    SI_AVOID_REVISIT,
    SI_BEST_NODES,
    SI_FINISH_AT,
) = range(13)
SI_SIZE = 13

# --- tunable search parameters ------------------------------------------------------------
# Defaults below; override with a params.json next to this file ({"NAME": value, ...}) or the
# environment variable SAGE_PARAMS="NAME=value,NAME=value". Read once at import, before the
# numba functions compile, so they become compile-time constants.
PARAMS = dict(
    RFP_DEPTH=8,
    RFP_MARGIN=75,
    RFP_IMPROVING=60,
    NMP_BASE=3,
    NMP_DEPTH_DIV=3,
    NMP_EVAL_DIV=200,
    NMP_VERIFY_DEPTH=12,
    IIR_DEPTH=4,
    SE_DEPTH=7,
    SE_MARGIN=2,
    SE_DOUBLE_MARGIN=25,
    LMR_BASE=0.8,
    LMR_DIV=2.2,
    LMR_HIST_DIV=8000,
    LMP_BASE=3,
    FUT_BASE=100,
    FUT_MULT=100,
    HIST_PRUNE=3000,
    SEE_QUIET=25,
    SEE_CAPTURE=90,
    QS_FUTILITY=150,
    HIST_BONUS_MULT=250,
    HIST_BONUS_SUB=200,
    HIST_BONUS_MAX=2000,
    ASP_WINDOW=25,
    # --- switches for ideas under test; 0 = off = previous behaviour ---
    CORR_MODE=0,
    CORR_RATE=40,
    CORR_PAWN_W=32,
    CORR_NP_W=32,
    CORR_CONT_W=32,
    CORR_MINOR_W=0,
    RAZOR=0,
    RFP_MID=0,
    QS_MID=0,
    SPROB=0,
    DEEPER=0,
    CONT4=0,
    PRIOR_BONUS=0,
    PAWNHIST=0,
    TM_STABILITY=0,
    TM_FALL=0,
    TM_EFFORT=0,
    TM_FINISH=0,
    TM_FINISH_EXT=125,
    TTPV=0,
    LMR_CUT=1,
    NEGEXT=0,
    CAPFUT=0,
    OPPW=0,
    HINDSIGHT=0,
    ASP_MID=0,
    ASP_MULT=3.0,
    TT_WAY2=0,
    TT_BITS=23,
)


def _load_params():
    import json

    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "params.json")
    if os.path.exists(path):
        with open(path) as f:
            for k, v in json.load(f).items():
                if k in PARAMS:
                    PARAMS[k] = type(PARAMS[k])(v)
    for item in os.environ.get("SAGE_PARAMS", "").split(","):
        if "=" in item:
            k, v = item.split("=", 1)
            if k.strip() in PARAMS:
                PARAMS[k.strip()] = type(PARAMS[k.strip()])(float(v))


_load_params()
globals().update(PARAMS)
TT_SIZE = 1 << TT_BITS
TT_MASK = TT_SIZE - 1

# Search stack columns (row = ply + SS_OFF so that ply-4 is still addressable)
SS_OFF = 4
SS_EVAL, SS_PT, SS_EXCL, SS_DEXT, SS_MOVE, SS_RED = 0, 1, 2, 3, 4, 5
SS_ROWS = 128 + 2 + 2 * SS_OFF

# History tables are indexed by piece*120 + to-square (mailbox) for continuation/capture
# history and by side, from*120 + to for the butterfly table.
PT_SIZE = 13 * 120
HIST_MAX = 16384

# Late move reduction table (quiet moves)
LMR = np.zeros((64, 64), dtype=np.int32)
LMR_Q = np.zeros_like(LMR)
for _d in range(1, 64):
    for _m in range(1, 64):
        LMR[_d, _m] = int(LMR_BASE + math.log(_d) * math.log(_m) / LMR_DIV)
        LMR_Q[_d, _m] = round(256 * (LMR_BASE + math.log(_d) * math.log(_m) / LMR_DIV))

# Move ordering buckets
SC_TT = 1 << 30
SC_GOOD_CAP = 100_000_000
SC_KILLER1 = 90_000_000
SC_KILLER2 = 89_000_000
SC_COUNTER = 88_000_000
SC_BAD_CAP = -50_000_000
SC_UNDERPROMO = -60_000_000
SC_TRIED = 1  # marks a move that was searched (after picking)
SC_SKIPPED = 0  # marks a move that was pruned or illegal


@fixed((int64, int64, int64, int64, int64, int64))
def tt_pack(move, score, depth, flag, gen, pv):
    return (
        (np.int64(move) & 0x1FFFFF)
        | (np.int64(score + 32768) << 21)
        | (np.int64(depth) << 37)
        | (np.int64(flag) << 45)
        | (np.int64(gen) << 47)
        | (np.int64(pv) << 55)
    )


# Transposition table: one int64[2 * TT_SIZE] array, slot i = (tt[2i], tt[2i+1]) so a probe
# touches one cache line. tt[2i] holds the key with its low 16 bits replaced by the raw static
# eval (the index already fixes the key's low TT_BITS bits, so key bits 16.. identify it).
# tt[2i+1] holds the packed move/score/depth/flag/generation word.
KEY_HI = ~np.int64(0xFFFF)


@fixed((int64[::1], int64, int64))
def tt_match(tt, idx, key):
    return ((tt[2 * idx] ^ key) & KEY_HI) == 0


@intrinsic
def _fetch(ctx, tt, idx):
    """Start loading tt[idx] into the caches. A hint only: no result depends on it."""
    if tt.dtype != int64 or tt.ndim != 1 or tt.layout != "C" or idx != int64:
        raise TypeError("expected a contiguous int64 table and an int64 index")

    def emit(context, b, signature, args):
        data = context.make_array(signature.args[0])(context, b, value=args[0]).data
        ptr = b.bitcast(b.gep(data, [args[1]]), ir.IntType(8).as_pointer())
        i32 = ir.IntType(32)
        kind = ir.FunctionType(ir.VoidType(), [ptr.type, i32, i32, i32])
        name = "llvm.prefetch.p0"
        f = b.module.globals.get(name) or ir.Function(b.module, kind, name=name)
        b.call(f, [ptr, i32(0), i32(3), i32(1)])
        return context.get_dummy_value()

    return void(tt, idx), emit


@njit(cache=False, inline="always")
def tt_find(tt, key):
    idx = key & TT_MASK
    if TT_WAY2:
        idx &= ~np.int64(1)
        if ((tt[2 * idx] ^ key) & KEY_HI) != 0 and (
            (tt[2 * idx + 2] ^ key) & KEY_HI
        ) == 0:
            idx += 1
    return idx


@fixed((int64[::1], int64))
def tt_raw(tt, idx):
    return ((tt[2 * idx] & 0xFFFF) ^ 0x8000) - 0x8000


@fixed((int64[::1], int64, int64, int64, int64, int64, int64, int64, int64, int64))
def tt_store(tt, key, move, score, depth, flag, ply, gen, raw_eval, pv):
    idx = tt_find(tt, key)
    if TT_WAY2 and not tt_match(tt, idx, key):
        a = tt[2 * idx + 1]
        b = tt[2 * idx + 3]
        va = ((a >> 37) & 0xFF) - 8 * ((gen - ((a >> 47) & 0xFF)) & 0xFF)
        vb = ((b >> 37) & 0xFF) - 8 * ((gen - ((b >> 47) & 0xFF)) & 0xFF)
        if vb < va:
            idx += 1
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
    tt[2 * idx + 1] = tt_pack(move, score, depth, flag, gen, pv)


@fixed((int32[::1], int64, int64, uint64))
def least_attacker(st, to, side, occupied):
    # Retain the original tie order including the first black pawn
    # and the order of rays when there are several equal attackers.
    bb = st.view(np.uint64)
    us = bb[COLOUR + side] & occupied
    s = SQ64[to]
    pawns = us & bb[TYPE + WP] & PAWNS[side, s]
    if pawns:
        if pawns & FIRST_PAWN[side, s]:
            return to - 11 if side == WHITE else to + 11
        return to - 9 if side == WHITE else to + 9
    knights = us & bb[TYPE + WN] & JUMPS[s]
    if knights:
        return SQ120[lowest_set_bit(knights)]
    queen = bb[TYPE + WQ]
    line = us & (
        (DIAG[s] & (queen | bb[TYPE + WB])) | (ORTH[s] & (queen | bb[TYPE + WR]))
    )
    best = 0
    rank = 64
    while line:
        t = lowest_set_bit(line)
        if not (BETWEEN[s, t] & occupied):
            bit = BIT[SQ120[t]]
            group = 2 if queen & bit else (0 if bb[TYPE + WB] & bit else 1)
            key = 8 * group + PRIORITY[s, t]
            if key < rank:
                best, rank = SQ120[t], key
        line &= line - np.uint64(1)
    if best:
        return best
    kings = us & bb[TYPE + WK] & STEPS[s]
    if kings:
        return SQ120[lowest_set_bit(kings)]
    return 0


@fixed((int8[::1], int64, int64, int32[::1]))
def see_ge(bd, m, threshold, st):
    """Static exchange evaluation: does move m win at least `threshold` centipawns?
    Clear local occupancy bits for x-rays without changing the board."""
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
    bb = st.view(np.uint64)
    occupied = (bb[COLOUR] | bb[COLOUR + 1]) ^ BIT[fr]
    if m & F_EP:
        csq = to - 10 if side == WHITE else to + 10
        occupied ^= BIT[csq]
    stm = side
    res = 1
    while True:
        stm ^= 1
        s = least_attacker(st, to, stm, occupied)
        if s == 0:
            break
        p = bd[s]
        res ^= 1
        if PIECE_TYPE[p] == 6:
            # the king may only capture when the other side has nothing left to recapture with
            if least_attacker(st, to, stm ^ 1, occupied) != 0:
                res ^= 1
            break
        swap = PIECE_VAL[p] - swap
        if swap < res:
            break
        occupied ^= BIT[s]
    return res == 1


@njit(cache=False, inline="always")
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


@njit(cache=False, nogil=True, error_model="numpy")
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


MIX = (
    np.uint64(0x9E3779B97F4A7C15),
    np.uint64(0xC2B2AE3D27D4EB4F),
    np.uint64(0x165667B19E3779F9),
    np.uint64(0x27D4EB2F165667C5),
    np.uint64(0xD6E8FEB86659FD93),
)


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
        h = (h ^ (h >> np.uint64(31))) + (
            (minors | bb[TYPE + 3] | bb[TYPE + 6]) & own
        ) * MIX[3]
    h = (h ^ (h >> np.uint64(32))) * MIX[1]
    return np.int64(h >> np.uint64(50))


CORR_LIM = 1024


@njit(cache=False, inline="always")
def corr_static(corr, corrnp, corrcont, st, side, pkey, p1, p2, raw):
    a = np.int64(corr[side, pkey & (CORR_SIZE - 1)]) * CORR_PAWN_W
    b = np.int64(corrnp[0, side, piece_key(st, 0)]) * CORR_NP_W
    c = np.int64(corrnp[1, side, piece_key(st, 1)]) * CORR_NP_W
    d = np.int64(0)
    if p1 >= 0 and p2 >= 0:
        d = np.int64(corrcont[p2, p1]) * CORR_CONT_W
    v = a + b + c + d
    disagreement = (abs(a) + abs(b) + abs(c) + abs(d) - abs(v)) // CORR_LIM
    value = raw + v // CORR_LIM
    return min(MATE_BOUND - 1, max(-MATE_BOUND + 1, value)), disagreement


@njit(cache=False, inline="always")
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


@fixed(
    (
        int8[::1],
        int32[::1],
        int32[::1],
        int64,
        int64,
        int32[:, ::1],
        int32[:, ::1],
        int16[:, ::1],
        int32[:, ::1],
        int64,
        int64,
        int64,
        int64,
        int64,
        int16[:, ::1],
        int64,
    )
)
def score_moves(
    bd,
    mv,
    sc,
    n,
    tt_move,
    killers,
    history,
    cont,
    caphist,
    ply,
    prev_pt,
    prev2_pt,
    counter_move,
    prev4_pt,
    pawnhist,
    ph,
):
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
            if CONT4 and prev4_pt >= 0:
                s += cont[prev4_pt, pt] // 2
            if PAWNHIST:
                s += pawnhist[ph, pt]
            sc[i] = s


@fixed((int8[::1], int32[::1], int32[::1], int64, int64, int32[::1]))
def pick_next(bd, mv, sc, n, i, st):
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
            if (
                vic != EMPTY
                and PIECE_VAL[bd[fr]] > PIECE_VAL[vic]
                and not see_ge(bd, m, 0, st)
            ):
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
    sinfo[SI_CHECK] += 1
    if (sinfo[SI_CHECK] & 255) == 0:
        with objmode(now="f8"):
            now = time.perf_counter()
        if now >= tinfo[0]:
            # TM_FINISH: tinfo[1] is a second deadline for a nearly complete iteration
            if not (
                TM_FINISH
                and now < tinfo[1]
                and sinfo[SI_FINISH_AT] > 0
                and sinfo[SI_ROOT_DEPTH] >= sinfo[SI_FINISH_AT]
            ):
                sinfo[SI_STOP] = 1


@fixed((int8[::1], int32[::1], int32[:, ::1], int64[::1], int32[::1]))
def has_legal_move(bd, st, undo, hs, buf):
    if FAST_LEGAL:
        side = st[ST_SIDE]
        fr = st[ST_KSQ_W] if side == WHITE else st[ST_KSQ_B]
        for k in range(8):
            to = fr + K_OFF[k]
            victim = bd[to]
            if (
                victim < 0
                or PIECE_COLOR[victim] == side
                or victim == WK
                or victim == BK
            ):
                continue
            m = fr | (to << 7) | (F_CAPTURE if victim else 0)
            if make_move(bd, st, undo, hs, m):
                unmake_move(bd, st, undo, m)
                return True
    n = gen_moves(bd, st, buf, False)
    for i in range(n):
        m = buf[i]
        if make_move(bd, st, undo, hs, m):
            unmake_move(bd, st, undo, m)
            return True
    return False


@fixed((int8[::1], int32[:, :, ::1], int64, int16[:, ::1]))
def common_dead_material(bd, acc, ply, w1):
    # Cheap gate from the unchanged evaluator's incremental piece count.
    # Recognize K/K, K+minor/K and same-colour bishop-only four-man positions.
    count = acc[ply, 0, w1.shape[1] + 15]
    if count > 4:
        return False
    minors = 0
    knights = 0
    colour = -1
    for i in range(64):
        p = bd[SQ120[i]]
        typ = PIECE_TYPE[p]
        if typ == 0 or typ == 6:
            continue
        if typ != 2 and typ != 3:
            return False
        minors += 1
        if typ == 2:
            knights += 1
        else:
            c = ((i // 8) + (i % 8)) & 1
            if colour >= 0 and colour != c:
                return False
            colour = c
    return minors <= 1 or knights == 0


@njit(cache=False, nogil=True, error_model="numpy")
def legal_checking_move(bd, st, undo, hs, m):
    if not make_move(bd, st, undo, hs, m):
        return False
    side = st[ST_SIDE]
    king = st[ST_KSQ_W] if side == WHITE else st[ST_KSQ_B]
    check = attacked(st, king, side ^ 1)
    unmake_move(bd, st, undo, m)
    return check


# Work varies by engine, not by recursive call. Pass a single owner and
# take short-lived typed views. Neural parameters can have different shapes.
from numba import from_dtype
from zboard import HIST, MAX_PLY

WORK_DTYPE = np.dtype(
    [
        ("bd", np.int8, (120,)),
        ("st", np.int32, (26,)),
        ("undo", np.int32, (MAX_PLY + 2, 22)),
        ("hs", np.int64, (HIST,)),
        ("sinfo", np.int64, (SI_SIZE,)),
        ("tinfo", np.float64, (2,)),
        ("ss", np.int64, (SS_ROWS, 6)),
        ("mvbuf", np.int32, (MAX_PLY + 2, 256)),
        ("scbuf", np.int32, (MAX_PLY + 2, 256)),
        ("killers", np.int32, (MAX_PLY + 2, 2)),
        ("history", np.int32, (2, 120 * 120)),
        ("counter", np.int32, (PT_SIZE,)),
        ("caphist", np.int32, (PT_SIZE, 13)),
        ("cont", np.int16, (PT_SIZE, PT_SIZE)),
        ("corr", np.int32, (2, CORR_SIZE)),
        ("corrnp", np.int16, (3, 2, CORR_SIZE)),
        ("corrcont", np.int16, (PT_SIZE, PT_SIZE) if CORR_MODE else (1, 1)),
        ("pawnhist", np.int16, (1024, PT_SIZE) if PAWNHIST else (1, 1)),
        ("tt", np.int64, (2 * TT_SIZE,)),
    ],
    align=True,
)
WORK = from_dtype(WORK_DTYPE)


@fixed(
    int64(WORK[::1], int64, int64, int64, int32[:, :, ::1], int16[:, ::1], int16[::1])
)
def qsearch(work, alpha, beta, mode, acc, w1, w2):
    state = work[0]
    bd = state["bd"][:]
    st = state["st"][:]
    undo = state["undo"][:]
    hs = state["hs"][:]
    sinfo = state["sinfo"][:]
    tinfo = state["tinfo"][:]
    ss = state["ss"][:]
    mvbuf = state["mvbuf"][:]
    scbuf = state["scbuf"][:]
    caphist = state["caphist"][:]
    corr = state["corr"][:]
    corrnp = state["corrnp"][:]
    corrcont = state["corrcont"][:]
    tt = state["tt"][:]
    sinfo[SI_NODES] += 1
    check_time(sinfo, tinfo)
    if sinfo[SI_STOP]:
        return 0
    ply = st[ST_PLY]
    if CORRECTIONS and common_dead_material(bd, acc, ply, w1):
        return 0
    if ply > sinfo[SI_SELDEPTH]:
        sinfo[SI_SELDEPTH] = ply
    if ply >= 120:
        return evaluate_net(bd, st, acc, ply, w1, w2)
    if st[ST_HALF] >= 100:
        return 0
    pv_node = beta - alpha > 1
    side = st[ST_SIDE]
    ksq = st[ST_KSQ_W] if side == WHITE else st[ST_KSQ_B]
    incheck = attacked(st, ksq, side ^ 1)

    key = hs[st[ST_HISTLEN] + ply]
    idx = tt_find(tt, key)
    tt_hit = tt_match(tt, idx, key)
    tt_move = 0
    tt_score = 0
    tt_flag = 0
    raw = EVAL_NONE
    data = np.int64(0)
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
        if not pv_node:
            if (
                tt_flag == TT_EXACT
                or (tt_flag == TT_LOWER and tt_score >= beta)
                or (tt_flag == TT_UPPER and tt_score <= alpha)
            ):
                return tt_score

    mv = mvbuf[ply]
    sc = scbuf[ply]
    if incheck:
        stand = -INF
        raw = EVAL_NONE
        n = gen_moves(bd, st, mv, False)
    else:
        if raw == EVAL_NONE:
            raw = evaluate_net(bd, st, acc, ply, w1, w2)
        qrow = ply + SS_OFF
        stand, _ = corr_static(
            corr,
            corrnp,
            corrcont,
            st,
            side,
            np.int64(st[ST_PAWN_KEY]),
            ss[qrow - 1, SS_PT] if ply >= 1 else -1,
            ss[qrow - 2, SS_PT] if ply >= 2 else -1,
            raw,
        )
        if tt_hit and (
            (tt_flag == TT_LOWER and tt_score > stand)
            or (tt_flag == TT_UPPER and tt_score < stand)
            or tt_flag == TT_EXACT
        ):
            stand = tt_score
        if stand >= beta:
            if not tt_hit:
                if QS_MID and abs(stand) < MATE_BOUND:
                    stand = (stand + beta) // 2
                tt_store(tt, key, 0, stand, 0, TT_LOWER, ply, sinfo[SI_GEN], raw, 0)
            return stand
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
        m = pick_next(bd, mv, sc, n, i, st)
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
            if not see_ge(bd, m, 0, st):
                continue
        elif (
            legal > 0
            and best > -MATE_BOUND
            and not (m & F_CAPTURE)
            and not (m & M_PROMO)
        ):
            # once an evasion is known, quiet evasions are rarely needed in qsearch
            if legal >= 2:
                continue
        p = bd[m & M_FROM]
        if not make_move(bd, st, undo, hs, m):
            continue
        _fetch(tt, 2 * (hs[st[ST_HISTLEN] + ply + 1] & TT_MASK))
        if mode >= 1:
            nn_commit(st, p, undo[ply, 0], m, acc, ply, w1, 1)
        legal += 1
        if CORR_MODE:
            ss[ply + SS_OFF, SS_PT] = p * 120 + ((m & M_TO) >> 7)
        score = -qsearch(work, -beta, -alpha, mode, acc, w1, w2)
        unmake_move(bd, st, undo, m)
        if sinfo[SI_STOP]:
            return 0
        if score > best:
            best = score
            if score > alpha:
                best_move = m
                alpha = score
                if alpha >= beta:
                    break
    if incheck and legal == 0:
        return -MATE + ply
    flag = TT_LOWER if best >= beta else TT_UPPER
    tt_store(
        tt,
        key,
        best_move,
        best,
        0,
        flag,
        ply,
        sinfo[SI_GEN],
        raw,
        1 if TTPV and tt_hit and (data >> 55) & 1 else 0,
    )
    return best


@fixed(
    int64(
        WORK[::1],
        int64,
        int64,
        int64,
        int64,
        int32[:, :, ::1],
        int16[:, ::1],
        int16[::1],
        boolean,
        boolean,
    )
)
def negamax(work, depth, alpha, beta, mode, acc, w1, w2, can_null, cut_node):
    state = work[0]
    bd = state["bd"][:]
    st = state["st"][:]
    undo = state["undo"][:]
    hs = state["hs"][:]
    sinfo = state["sinfo"][:]
    tinfo = state["tinfo"][:]
    ss = state["ss"][:]
    mvbuf = state["mvbuf"][:]
    scbuf = state["scbuf"][:]
    killers = state["killers"][:]
    history = state["history"][:]
    counter = state["counter"][:]
    caphist = state["caphist"][:]
    cont = state["cont"][:]
    pawnhist = state["pawnhist"][:]
    corr = state["corr"][:]
    corrnp = state["corrnp"][:]
    corrcont = state["corrcont"][:]
    tt = state["tt"][:]
    ply = st[ST_PLY]
    if CORRECTIONS and common_dead_material(bd, acc, ply, w1):
        return 0
    hl = st[ST_HISTLEN]
    is_root = ply == 0
    pv_node = beta - alpha > 1
    row = ply + SS_OFF
    excluded = ss[row, SS_EXCL]

    side = st[ST_SIDE]
    if not is_root:
        if st[ST_HALF] >= 100 or is_repetition(hs, hl, ply, st[ST_HALF]):
            k = st[ST_KSQ_W] if side == WHITE else st[ST_KSQ_B]
            if attacked(st, k, side ^ 1) and not has_legal_move(
                bd, st, undo, hs, mvbuf[ply]
            ):
                return -MATE + ply
            return 0
        if ply >= 120:
            return evaluate_net(bd, st, acc, ply, w1, w2)
        # mate distance pruning
        a = -MATE + ply
        if a > alpha:
            alpha = a
        b = MATE - ply - 1
        if b < beta:
            beta = b
        if alpha >= beta:
            return alpha

    ksq = st[ST_KSQ_W] if side == WHITE else st[ST_KSQ_B]
    incheck = attacked(st, ksq, side ^ 1)
    if incheck:
        depth += 1
    # Runtime booleans (not literals): numba would otherwise specialise the recursive call
    # on Literal[bool](True/False) and compile this function several times at import.
    yes = ply >= 0
    no = ply < 0

    if depth <= 0:
        return qsearch(work, alpha, beta, mode, acc, w1, w2)

    sinfo[SI_NODES] += 1
    check_time(sinfo, tinfo)
    if sinfo[SI_STOP]:
        return 0
    if ply > sinfo[SI_SELDEPTH]:
        sinfo[SI_SELDEPTH] = ply

    # transposition table
    key = hs[hl + ply]
    idx = tt_find(tt, key)
    tt_pv = pv_node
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
        if TTPV and (data >> 55) & 1:
            tt_pv = True
        if tt_score > MATE_BOUND:
            tt_score -= ply
        elif tt_score < -MATE_BOUND:
            tt_score += ply
        if not pv_node and tt_depth >= depth:
            if (
                tt_flag == TT_EXACT
                or (tt_flag == TT_LOWER and tt_score >= beta)
                or (tt_flag == TT_UPPER and tt_score <= alpha)
            ):
                return tt_score

    # static evaluation (raw net output kept on the stack for the improving heuristic)
    disagreement = 0
    if incheck:
        raw = EVAL_NONE
        static_eval = -INF
        ss[row, SS_EVAL] = EVAL_NONE
    elif excluded != 0:
        static_eval = ss[row, SS_EVAL]
    else:
        if raw == EVAL_NONE:
            raw = evaluate_net(bd, st, acc, ply, w1, w2)
        pkey = st[ST_PAWN_KEY]
        static_eval, disagreement = corr_static(
            corr,
            corrnp,
            corrcont,
            st,
            side,
            pkey,
            ss[row - 1, SS_PT] if ply >= 1 else -1,
            ss[row - 2, SS_PT] if ply >= 2 else -1,
            raw,
        )
        ss[row, SS_EVAL] = static_eval
        if tt_hit:
            # use the table score as a better static estimate when its bound allows it
            if (
                (tt_flag == TT_LOWER and tt_score > static_eval)
                or (tt_flag == TT_UPPER and tt_score < static_eval)
                or tt_flag == TT_EXACT
            ):
                static_eval = tt_score
    improving = False
    if not incheck and ply >= 2:
        prev = ss[row - 2, SS_EVAL]
        if prev == EVAL_NONE and ply >= 4:
            prev = ss[row - 4, SS_EVAL]
        improving = prev == EVAL_NONE or ss[row, SS_EVAL] > prev
    # grandchildren start without killers; children keep those found under cousin nodes
    killers[ply + 2, 0] = 0
    killers[ply + 2, 1] = 0

    opp_worse = False
    if (
        (OPPW or HINDSIGHT)
        and not incheck
        and ply >= 1
        and ss[row - 1, SS_EVAL] != EVAL_NONE
    ):
        opp_worse = ss[row, SS_EVAL] > -ss[row - 1, SS_EVAL] + 2
        if HINDSIGHT and excluded == 0:
            pr = ss[row - 1, SS_RED]
            if pr >= 3 and not opp_worse:
                depth += 1
            elif (
                pr >= 2 and depth >= 2 and ss[row, SS_EVAL] + ss[row - 1, SS_EVAL] > 120
            ):
                depth -= 1
    do_null = False
    if not pv_node and not incheck and excluded == 0:
        if (
            RAZOR
            and depth <= 4
            and static_eval + RAZOR + RAZOR * depth * depth <= alpha
            and abs(alpha) < MATE_BOUND
        ):
            v = qsearch(work, alpha, beta, mode, acc, w1, w2)
            if v <= alpha or sinfo[SI_STOP]:
                return v
        # reverse futility pruning
        if (
            depth <= RFP_DEPTH
            and static_eval
            - (
                RFP_MARGIN * depth + min(64, disagreement * 2)
                - (RFP_IMPROVING if improving else 0)
                - (OPPW if OPPW and opp_worse else 0)
            )
            >= beta
            and static_eval < MATE_BOUND
        ):
            if RFP_MID and beta > -MATE_BOUND:
                return (static_eval + beta) // 2
            return static_eval
        do_null = (
            can_null
            and depth >= 3
            and static_eval >= beta
            and ss[row, SS_EVAL] >= beta - 20 * depth + 180
            and has_non_pawn(bd, side)
        )
    null_depth = depth

    # internal iterative reduction: no hash move on a deep node -> reduce
    if tt_move == 0 and depth >= IIR_DEPTH and excluded == 0:
        depth -= 1

    if (
        SPROB
        and not pv_node
        and excluded == 0
        and tt_hit
        and tt_flag != TT_UPPER
        and tt_depth >= depth - 4
        and tt_score >= beta + SPROB
        and abs(beta) < MATE_BOUND
        and abs(tt_score) < MATE_BOUND
    ):
        return beta + SPROB

    se_ok = (
        not is_root
        and depth >= SE_DEPTH
        and tt_move != 0
        and excluded == 0
        and (tt_flag == TT_LOWER or tt_flag == TT_EXACT)
        and tt_depth >= depth - 3
        and abs(tt_score) < MATE_BOUND
    )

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
            r = (
                NMP_BASE
                + null_depth // NMP_DEPTH_DIV
                + min(3, (static_eval - beta) // NMP_EVAL_DIV)
            )
            ss[row, SS_PT] = -1
            make_null(bd, st, undo, hs)
            if mode >= 1:
                h = w1.shape[1]
                # A null move keeps the board. The child may be needed as an update source.
                w = sets(acc, ply + 1)
                for k in range(8):
                    w[k] = st.view(np.uint64)[COLOUR + k]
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
            ss[row, SS_MOVE] = 0
            ss[row, SS_RED] = 0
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
        v = negamax(work, a_depth, a_alpha, a_beta, mode, acc, w1, w2, no, a_cut)
        if aux == 1:
            unmake_null(st, undo)
            if sinfo[SI_STOP]:
                return 0
            v = -v
            if v >= beta:
                if v > MATE_BOUND:
                    v = beta
                if null_depth < NMP_VERIFY_DEPTH:
                    return v
                null_score = v
                aux = 2
            else:
                aux = 3 if se_ok else 0
        elif aux == 2:
            if sinfo[SI_STOP]:
                return 0
            if v >= beta:
                return null_score
            aux = 3 if se_ok else 0
        else:
            ss[row, SS_EXCL] = 0
            if sinfo[SI_STOP]:
                return 0
            if v < se_beta:
                tt_ext = 1
                if (
                    not pv_node
                    and v < se_beta - SE_DOUBLE_MARGIN
                    and ss[row, SS_DEXT] <= 6
                ):
                    tt_ext = 2
            elif se_beta >= beta:
                return se_beta
            elif tt_score >= beta:
                tt_ext = -2 if NEGEXT and not pv_node else -1
            elif NEGEXT and cut_node:
                tt_ext = -1
            aux = 0

    prev_pt = ss[row - 1, SS_PT] if ply >= 1 else -1
    prev2_pt = ss[row - 2, SS_PT] if ply >= 2 else -1
    counter_move = counter[prev_pt] if prev_pt >= 0 else 0
    prev4_pt = ss[row - 4, SS_PT] if ply >= 4 else -1
    ph = np.int64(st[ST_PAWN_KEY]) & 1023
    tt_noisy = tt_move != 0 and ((tt_move & F_CAPTURE) != 0 or (tt_move & M_PROMO) != 0)

    mv = mvbuf[ply]
    sc = scbuf[ply]
    n = gen_moves(bd, st, mv, False)
    score_moves(
        bd,
        mv,
        sc,
        n,
        tt_move,
        killers,
        history,
        cont,
        caphist,
        ply,
        prev_pt,
        prev2_pt,
        counter_move,
        prev4_pt,
        pawnhist,
        ph,
    )

    best = -INF
    best_move = 0
    alpha_orig = alpha
    legal = 0
    lmp_limit = (LMP_BASE + depth * depth) // (1 if improving else 2)

    for i in range(n):
        m = pick_next(bd, mv, sc, n, i, st)
        move_score = sc[i]
        sc[i] = SC_SKIPPED
        if m == excluded:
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
            if CONT4 and prev4_pt >= 0:
                hscore += cont[prev4_pt, pt] // 2
            if PAWNHIST:
                hscore += pawnhist[ph, pt]

        # move-count, futility, history and SEE pruning
        if not is_root and legal > 0 and best > -MATE_BOUND:
            if is_quiet:
                lmr_d = depth - 1 - LMR[min(depth, 63), min(legal + 1, 63)]
                if lmr_d < 0:
                    lmr_d = 0
                if depth <= 8 and legal >= lmp_limit:
                    continue
                if (
                    not incheck
                    and lmr_d <= 8
                    and static_eval + FUT_BASE + FUT_MULT * lmr_d <= alpha
                ):
                    continue
                if lmr_d <= 4 and hscore < -HIST_PRUNE * depth:
                    continue
                if lmr_d <= 8 and not see_ge(bd, m, -SEE_QUIET * lmr_d * lmr_d, st):
                    continue
            elif (
                CAPFUT
                and is_capture
                and not incheck
                and (m & M_PROMO) == 0
                and depth <= 6
                and static_eval + CAPFUT + CAPFUT * depth + PIECE_VAL[bd[to]] <= alpha
            ):
                continue
            elif (
                depth <= 8
                and move_score < SC_GOOD_CAP
                and not see_ge(bd, m, -SEE_CAPTURE * depth, st)
            ):
                continue

        if not make_move(bd, st, undo, hs, m):
            continue
        _fetch(tt, 2 * (hs[st[ST_HISTLEN] + ply + 1] & TT_MASK))
        if mode >= 1:
            nn_commit(st, p, undo[ply, 0], m, acc, ply, w1, 1)
        if is_root:
            if sinfo[SI_AVOID_REVISIT] and is_revisit(
                hs, st[ST_HISTLEN], ply + 1, st[ST_HALF]
            ):
                unmake_move(bd, st, undo, m)
                continue
            sinfo[SI_ROOT_DEPTH] = legal + 1
        root_n0 = sinfo[SI_NODES]
        legal += 1
        sc[i] = SC_TRIED
        ss[row, SS_PT] = pt
        ss[row, SS_MOVE] = m
        nksq = st[ST_KSQ_W] if st[ST_SIDE] == WHITE else st[ST_KSQ_B]
        gives_check = attacked(st, nksq, side)
        ext = tt_ext if m == tt_move else 0
        new_depth = depth - 1 + ext
        ss[row + 1, SS_DEXT] = ss[row, SS_DEXT] + (1 if ext >= 2 else 0)
        red = 0
        if legal > 1 and depth >= 3 and (is_quiet or move_score < SC_GOOD_CAP):
            red = LMR[min(depth, 63), min(legal, 63)]
            if is_quiet:
                base = LMR_Q[min(depth, 63), min(legal, 63)]
                red = (base - hscore * 256 // LMR_HIST_DIV + 128) // 256
                if move_score >= SC_COUNTER:
                    red -= 1
            else:
                red = red // 2
            if pv_node:
                red -= 1
            if not improving:
                red += 1
            if cut_node:
                red += LMR_CUT
            if TTPV and tt_pv and not pv_node:
                red -= 1
            if gives_check:
                red -= 1
            if tt_noisy:
                red += 1
            if red < 0:
                red = 0
            if red > new_depth - 1:
                red = max(0, new_depth - 1)
        # PVS with LMR. Stage 0: reduced null window, 1: full-depth null window,
        # 2: full window. A single recursive call site keeps numba compile time down.
        if legal == 1:
            stage = 2
        elif red > 0:
            stage = 0
        else:
            stage = 1
        score = 0
        while True:
            c_depth = new_depth
            c_alpha = -alpha - 1
            c_beta = -alpha
            c_cut = yes
            ss[row, SS_RED] = red if stage == 0 else 0
            if stage == 0:
                c_depth = new_depth - red
            elif stage == 1:
                c_cut = not cut_node
            else:
                c_alpha = -beta
                c_cut = (not pv_node) and (not cut_node) and legal == 1
            score = -negamax(
                work, c_depth, c_alpha, c_beta, mode, acc, w1, w2, yes, c_cut
            )
            if sinfo[SI_STOP] or score <= alpha:
                break
            if stage == 0:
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
            elif stage == 1 and pv_node and score < beta:
                stage = 2
            else:
                break
        unmake_move(bd, st, undo, m)
        if sinfo[SI_STOP]:
            return 0
        if score > best:
            best = score
            if score > alpha:
                best_move = m
                alpha = score
                if is_root:
                    sinfo[SI_ROOT_BEST] = m
                    sinfo[SI_ROOT_SCORE] = score
                    sinfo[SI_BEST_NODES] = sinfo[SI_NODES] - root_n0
                if alpha >= beta:
                    bonus = min(
                        HIST_BONUS_MULT * depth - HIST_BONUS_SUB, HIST_BONUS_MAX
                    )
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
                        if CONT4 and prev4_pt >= 0:
                            hist_update(cont, prev4_pt, pt, bonus // 2)
                        if PAWNHIST:
                            hist_update(pawnhist, ph, pt, bonus)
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
                            if CONT4 and prev4_pt >= 0:
                                hist_update(cont, prev4_pt, ppt, -bonus // 2)
                            if PAWNHIST:
                                hist_update(pawnhist, ph, ppt, -bonus)
                    break

    if legal == 0:
        if excluded != 0:
            return alpha
        if incheck:
            return -MATE + ply
        return (
            -sinfo[SI_CONTEMPT] if side == sinfo[SI_ROOT_SIDE] else sinfo[SI_CONTEMPT]
        )

    if (
        PRIOR_BONUS
        and best <= alpha_orig
        and excluded == 0
        and ply >= 1
        and prev_pt >= 0
    ):
        pm = ss[row - 1, SS_MOVE]
        if pm != 0 and (pm & F_CAPTURE) == 0 and (pm & M_PROMO) == 0:
            bonus = (
                max(50, min(HIST_BONUS_MULT * depth - HIST_BONUS_SUB, HIST_BONUS_MAX))
                * PRIOR_BONUS
                // 100
            )
            hist_update(
                history, side ^ 1, (pm & M_FROM) * 120 + ((pm & M_TO) >> 7), bonus
            )
            if prev2_pt >= 0:
                hist_update(cont, prev2_pt, prev_pt, bonus)

    if excluded == 0:
        flag = (
            TT_EXACT
            if best > alpha_orig and best < beta
            else (TT_LOWER if best >= beta else TT_UPPER)
        )
        tt_store(
            tt,
            key,
            best_move,
            best,
            depth,
            flag,
            ply,
            sinfo[SI_GEN],
            raw,
            1 if TTPV and tt_pv else 0,
        )
        if (
            not incheck
            and raw != EVAL_NONE
            and abs(best) < MATE_BOUND
            and (
                best_move == 0
                or ((best_move & F_CAPTURE) == 0 and (best_move & M_PROMO) == 0)
            )
            and not (flag == TT_LOWER and best <= static_eval)
            and not (flag == TT_UPPER and best >= static_eval)
        ):
            if CORR_MODE:
                corr_learn(
                    corr,
                    corrnp,
                    corrcont,
                    st,
                    side,
                    pkey,
                    prev_pt,
                    prev2_pt,
                    best - ss[row, SS_EVAL],
                    depth,
                )
            else:
                corr_update(corr, side, pkey, best - raw, depth)
    return best


def find_pv(bd, st, undo, hs, tt, max_len=12):
    """Walk the TT to extract the principal variation (for logging)."""
    from zboard import move_to_uci

    pv = []
    mvbuf = np.zeros(256, dtype=np.int32)
    made = []
    for _ in range(max_len):
        key = hs[st[ST_HISTLEN] + st[ST_PLY]]
        idx = int(tt_find(tt, np.int64(key)))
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

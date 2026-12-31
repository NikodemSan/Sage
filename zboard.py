"""Board core for the agent: 10x12 mailbox, pseudo-legal movegen, make/unmake, Zobrist hashing.

Everything hot is jitted with numba. Layout:
  bd    int8[120]   piece codes, 0 empty, 1..6 = white PNBRQK, 7..12 = black PNBRQK, -1 off board
  st    int32[26]   scalar state and eight packed masks
  undo  int32[MAX_PLY + 2, 22]  captured piece, rights, ep, halfmove, pawn key and masks
  hs    int64[HIST]  zobrist hash per ply (game history first, then search plies)
"""

import os
import numpy as np
import warnings


# Architecture is frozen in another file. Compile afresh so changing weights
# and netconfig cannot accidentally reuse code for another layout.
# The engine is single-threaded, so numba's reference counts on array views do not need
# atomic read-modify-write. On x86 every atomic RMW is a locked, fully serialising
# instruction (cheap on Apple silicon, expensive on Zen 4), and the search increfs/decrefs
# its array arguments millions of times per second. numba ships this switch for exactly
# this measurement; it must be set before the first compile builds the NRT module.
# (numba's own `_disable_atomicity` switch returns the old count, which would break the
# zero-count check in NRT_decref, so the helper is redefined here returning the new count.)
def _plain_inc_dec(module, op, ordering):
    from llvmlite import ir

    word = _nrtdynmod._word_type
    fn = ir.Function(
        module,
        ir.FunctionType(word, [word.as_pointer()]),
        name="nrt_atomic_{0}".format(op),
    )
    [ptr] = fn.args
    b = ir.IRBuilder(fn.append_basic_block())
    new = getattr(b, op)(b.load(ptr), ir.Constant(word, 1))
    b.store(new, ptr)
    b.ret(new)
    return fn


try:
    from numba.core.runtime import nrtdynmod as _nrtdynmod

    if os.environ.get("SAGE_ATOMIC_REFCOUNT", "0") != "1" and hasattr(
        _nrtdynmod, "_define_atomic_inc_dec"
    ):
        _nrtdynmod._define_atomic_inc_dec = _plain_inc_dec
except ImportError as exc:
    warnings.warn(f"Numba runtime has no optional refcount hook: {exc}")


# numba tests every signed index and adds the length when it is negative. No compiled function
# here uses a negative index (SAGE_CHECK_INDEX=1 traps on one), so the test is left out.
def _plain_index(context, builder, idxty, idx, size):
    kind = _nbtypes.intp if idxty.signed else _nbtypes.uintp
    value = context.cast(builder, idx, idxty, kind)
    if idxty.signed and os.environ.get("SAGE_CHECK_INDEX") == "1":
        from llvmlite import ir

        low = builder.icmp_signed("<", value, ir.Constant(value.type, 0))
        high = builder.icmp_signed(">=", value, size)
        with builder.if_then(builder.or_(low, high)):
            kind = ir.FunctionType(ir.VoidType(), [])
            builder.call(builder.module.declare_intrinsic("llvm.trap", (), kind), [])
    return value


try:
    from numba import types as _nbtypes
    from numba.np import arrayobj as _arrayobj

    if os.environ.get("SAGE_WRAP_INDEX", "0") != "1" and hasattr(
        _arrayobj, "fix_integer_index"
    ):
        _arrayobj.fix_integer_index = _plain_index
except ImportError as exc:
    warnings.warn(f"Numba has no index hook: {exc}")
from llvmlite import ir  # noqa: E402
from numba import types, uint64, boolean, int8, int16, int32, int64, float64, njit  # noqa: E402
from numba.extending import intrinsic  # noqa: E402


def fixed(sig, **kw):
    """njit with one pinned signature. Compiles eagerly, exactly once, and then refuses new
    specialisations, so literal or differently sized integer arguments are cast instead of
    triggering a second compile. This keeps import inside the 30 s init budget.

    Compile without the on-disk cache."""

    def deco(fn):
        # The engine only needs Python and nopython entry points.
        kw["no_cfunc_wrapper"] = True
        # Arrays are caller-owned. Keep NRT at the Python clock boundary.
        if fn.__name__ != "check_time":
            kw["_nrt"] = False
        d = njit(sig, cache=False, nogil=True, error_model="numpy", **kw)(fn)
        d.disable_compile()
        return d

    return deco


# --- constants -------------------------------------------------------------------------------
EMPTY, OFF = 0, -1
WP, WN, WB, WR, WQ, WK = 1, 2, 3, 4, 5, 6
BP, BN, BB, BR, BQ, BK = 7, 8, 9, 10, 11, 12
WHITE, BLACK = 0, 1

ST_SIDE, ST_EP, ST_CASTLE, ST_HALF, ST_KSQ_W, ST_KSQ_B, ST_PLY, ST_HISTLEN = (
    0,
    1,
    2,
    3,
    4,
    5,
    6,
    7,
)
ST_PAWN_KEY = 8
ST_OCCUPANCY = 10  # Aligned start of eight uint64 words.
PAWN_KEY_MASK = (1 << 31) - 1
MAX_PLY = 128
HIST = 1024

CASTLE_WK, CASTLE_WQ, CASTLE_BK, CASTLE_BQ = 1, 2, 4, 8

# move encoding
M_FROM, M_TO, M_PROMO = 0x7F, 0x7F << 7, 0x7 << 14
F_CAPTURE, F_EP, F_CASTLE, F_DOUBLE = 1 << 17, 1 << 18, 1 << 19, 1 << 20

SQ120 = np.array([21 + (s & 7) + 10 * (s >> 3) for s in range(64)], dtype=np.int32)
SQ64 = np.full(120, -1, dtype=np.int32)
for _s in range(64):
    SQ64[SQ120[_s]] = _s

N_OFF = np.array([-21, -19, -12, -8, 8, 12, 19, 21], dtype=np.int32)
B_OFF = np.array([-11, -9, 9, 11], dtype=np.int32)
R_OFF = np.array([-10, -1, 1, 10], dtype=np.int32)
K_OFF = np.array([-11, -10, -9, -1, 1, 9, 10, 11], dtype=np.int32)

CASTLE_MASK = np.full(120, 15, dtype=np.int32)
CASTLE_MASK[25] = 15 & ~(CASTLE_WK | CASTLE_WQ)  # e1
CASTLE_MASK[21] = 15 & ~CASTLE_WQ  # a1
CASTLE_MASK[28] = 15 & ~CASTLE_WK  # h1
CASTLE_MASK[95] = 15 & ~(CASTLE_BK | CASTLE_BQ)  # e8
CASTLE_MASK[91] = 15 & ~CASTLE_BQ  # a8
CASTLE_MASK[98] = 15 & ~CASTLE_BK  # h8

PIECE_VAL = np.array(
    [0, 100, 320, 330, 500, 900, 20000, 100, 320, 330, 500, 900, 20000], dtype=np.int32
)
PIECE_TYPE = np.array([0, 1, 2, 3, 4, 5, 6, 1, 2, 3, 4, 5, 6], dtype=np.int32)
PIECE_COLOR = np.array([-1, 0, 0, 0, 0, 0, 0, 1, 1, 1, 1, 1, 1], dtype=np.int32)

# Six type bitboards share a word array with the two colour bitboards.
# The mailbox remains the source of move encoding, hashing and evaluation.
COLOUR = ST_OCCUPANCY // 2
TYPE = COLOUR + 1  # TYPE + 1..6
BIT = np.zeros(120, dtype=np.uint64)
BIT[SQ120] = np.left_shift(np.uint64(1), np.arange(64, dtype=np.uint64))
CASTLE_ROOK = np.zeros(120, dtype=np.uint64)
for _k, _fr, _to in ((27, 28, 26), (23, 21, 24), (97, 98, 96), (93, 91, 94)):
    CASTLE_ROOK[_k] = BIT[_fr] | BIT[_to]

PAWNS = np.zeros((2, 64), dtype=np.uint64)
FIRST_PAWN = np.zeros((2, 64), dtype=np.uint64)
JUMPS = np.zeros(64, dtype=np.uint64)
STEPS = np.zeros(64, dtype=np.uint64)
DIAG = np.zeros(64, dtype=np.uint64)
ORTH = np.zeros(64, dtype=np.uint64)
BETWEEN = np.zeros((64, 64), dtype=np.uint64)
PRIORITY = np.zeros((64, 64), dtype=np.uint8)
for _ix, _center in enumerate(SQ120):
    for _by, _step in ((WHITE, -1), (BLACK, 1)):
        FIRST_PAWN[_by, _ix] = BIT[_center + _step * 11]
        PAWNS[_by, _ix] = FIRST_PAWN[_by, _ix] | BIT[_center + _step * 9]
    for _step in N_OFF:
        JUMPS[_ix] |= BIT[_center + _step]
    for _order, _step in enumerate(K_OFF):
        _sq = _center + _step
        STEPS[_ix] |= BIT[_sq]
        _path = np.uint64(0)
        while BIT[_sq]:
            BETWEEN[_ix, SQ64[_sq]] = _path
            PRIORITY[_ix, SQ64[_sq]] = _order
            _path |= BIT[_sq]
            _sq += _step
        if abs(_step) in (9, 11):
            DIAG[_ix] |= _path
        else:
            ORTH[_ix] |= _path


# The eight rays of a square in the order of B_OFF and R_OFF: their squares, whether these go
# up in number, and their moves (from | to << 7) from the nearest square outwards.
RAYS = np.zeros(64 * 8, dtype=np.uint64)
RAY_UP = np.array([0, 0, 1, 1, 0, 0, 1, 1], dtype=np.uint8)
RAY_MOVES = np.zeros(64 * 8 * 8, dtype=np.int32)
for _ix, _center in enumerate(SQ120):
    for _i, _step in enumerate((*B_OFF, *R_OFF)):
        _sq = _center + _step
        _k = 64 * _ix + 8 * _i
        while BIT[_sq]:
            RAYS[8 * _ix + _i] |= BIT[_sq]
            RAY_MOVES[_k] = _center | (_sq << 7)
            _k += 1
            _sq += _step


_rng = np.random.default_rng(20260904)
Z_PIECE = _rng.integers(-(2**63), 2**63 - 1, size=(13, 120), dtype=np.int64)
Z_CASTLE = _rng.integers(-(2**63), 2**63 - 1, size=16, dtype=np.int64)
Z_EP = _rng.integers(-(2**63), 2**63 - 1, size=120, dtype=np.int64)
Z_SIDE = np.int64(_rng.integers(-(2**63), 2**63 - 1, dtype=np.int64))


def new_state() -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    bd = np.full(120, OFF, dtype=np.int8)
    for s in range(64):
        bd[SQ120[s]] = EMPTY
    st = np.zeros(26, dtype=np.int32)
    undo = np.zeros((MAX_PLY + 2, 22), dtype=np.int32)
    hs = np.zeros(HIST, dtype=np.int64)
    return bd, st, undo, hs


CHAR_TO_PIECE = {
    "P": WP,
    "N": WN,
    "B": WB,
    "R": WR,
    "Q": WQ,
    "K": WK,
    "p": BP,
    "n": BN,
    "b": BB,
    "r": BR,
    "q": BQ,
    "k": BK,
}
PIECE_TO_CHAR = ".PNBRQKpnbrqk"


def set_fen(bd: np.ndarray, st: np.ndarray, fen: str) -> None:
    parts = fen.split()
    rows = parts[0].split("/")
    pawn_key = 0
    st[ST_OCCUPANCY:] = 0
    bb = st.view(np.uint64)
    for s in range(64):
        bd[SQ120[s]] = EMPTY
    for r, row in enumerate(rows):
        rank = 7 - r
        f = 0
        for ch in row:
            if ch.isdigit():
                f += int(ch)
            else:
                p = CHAR_TO_PIECE[ch]
                square = SQ120[rank * 8 + f]
                bd[square] = p
                bb[COLOUR + int(p >= BP)] |= BIT[square]
                bb[TYPE + PIECE_TYPE[p]] |= BIT[square]
                if p == WP or p == BP:
                    pawn_key ^= int(Z_PIECE[p, square]) & PAWN_KEY_MASK
                if p == WK:
                    st[ST_KSQ_W] = SQ120[rank * 8 + f]
                elif p == BK:
                    st[ST_KSQ_B] = SQ120[rank * 8 + f]
                f += 1
    st[ST_PAWN_KEY] = pawn_key
    st[ST_SIDE] = WHITE if parts[1] == "w" else BLACK
    c = 0
    if "K" in parts[2]:
        c |= CASTLE_WK
    if "Q" in parts[2]:
        c |= CASTLE_WQ
    if "k" in parts[2]:
        c |= CASTLE_BK
    if "q" in parts[2]:
        c |= CASTLE_BQ
    st[ST_CASTLE] = c
    st[ST_EP] = 0
    if parts[3] != "-":
        st[ST_EP] = SQ120[(ord(parts[3][0]) - 97) + 8 * (int(parts[3][1]) - 1)]
    st[ST_HALF] = int(parts[4]) if len(parts) > 4 else 0
    st[ST_PLY] = 0


def move_to_uci(m: int) -> str:
    fr = SQ64[m & M_FROM]
    to = SQ64[(m & M_TO) >> 7]
    s = (
        "abcdefgh"[fr & 7]
        + str((fr >> 3) + 1)
        + "abcdefgh"[to & 7]
        + str((to >> 3) + 1)
    )
    promo = (m & M_PROMO) >> 14
    if promo:
        s += "nbrq"[promo - 2]
    return s


# --- attack detection --------------------------------------------------------------------------
@intrinsic
def lowest_set_bit(typing_context, mask):
    signature = int32(mask)

    def emit(context, builder, signature, arguments):
        (value,) = arguments
        flag = ir.IntType(1)
        function_type = ir.FunctionType(value.type, [value.type, flag])
        intrinsic_fn = builder.module.declare_intrinsic(
            "llvm.cttz", [value.type], fnty=function_type
        )
        count = builder.call(intrinsic_fn, [value, ir.Constant(flag, 1)])
        return builder.trunc(count, ir.IntType(32))

    return signature, emit


@intrinsic
def _bit_count(ctx, mask):
    def emit(context, b, signature, args):
        kind = args[0].type
        f = b.module.declare_intrinsic(
            "llvm.ctpop", [kind], ir.FunctionType(kind, [kind])
        )
        return b.call(f, [args[0]])

    return int64(uint64), emit


@intrinsic
def _leading_zeros(ctx, mask):
    """For a mask that is not zero."""

    def emit(context, b, signature, args):
        kind = args[0].type
        flag = ir.IntType(1)
        f = b.module.declare_intrinsic(
            "llvm.ctlz", [kind], ir.FunctionType(kind, [kind, flag])
        )
        return b.call(f, [args[0], flag(1)])

    return uint64(uint64), emit


@intrinsic
def _put_ray(ctx, mv, n, table, at, last, flag):
    """mv[n : n + 8] = table[at : at + 8], with flag added to entry `last`."""
    if mv != int32[::1] or table.dtype != int32 or table.layout != "C":
        raise TypeError("expected contiguous int32 arrays")

    def emit(context, b, signature, args):
        i32 = ir.IntType(32)
        vec = ir.VectorType(i32, 8)
        out = context.make_array(signature.args[0])(context, b, value=args[0]).data
        src = context.make_array(signature.args[2])(context, b, value=args[2]).data

        def splat(x):
            one = b.insert_element(ir.Constant(vec, ir.Undefined), x, i32(0))
            return b.shuffle_vector(
                one, ir.Constant(vec, ir.Undefined), ir.Constant(vec, [0] * 8)
            )

        v = b.load(b.bitcast(b.gep(src, [args[3]]), vec.as_pointer()), align=4)
        hit = b.icmp_signed(
            "==", ir.Constant(vec, list(range(8))), splat(b.trunc(args[4], i32))
        )
        extra = b.select(hit, splat(b.trunc(args[5], i32)), ir.Constant(vec, [0] * 8))
        b.store(
            b.or_(v, extra),
            b.bitcast(b.gep(out, [args[1]]), vec.as_pointer()),
            align=4,
        )
        return context.get_dummy_value()

    return types.void(mv, int64, table, int64, int64, int64), emit


@njit(cache=False, inline="always")
def ray_reach(ray, up, occupied):
    """Squares of a ray up to and including its first occupied one."""
    x = ray & occupied
    if up:
        return ray & (x ^ (x - np.uint64(1)))
    top = np.uint64(63) - _leading_zeros(x | np.uint64(1))
    return ray & (np.uint64(0xFFFFFFFFFFFFFFFF) << top)


@fixed((int32[::1], int64, int64, uint64, uint64))
def threatened(st, sq, by, enemy, occupied):
    # The colour mask may already exclude the victim of a proposed move.
    # Only enemy type bits can be read, so no board edits are needed.
    bb = st.view(np.uint64)
    s = SQ64[sq]
    direct = (
        (PAWNS[by, s] & bb[TYPE + WP])
        | (JUMPS[s] & bb[TYPE + WN])
        | (STEPS[s] & bb[TYPE + WK])
    )
    if direct & enemy:
        return True
    queens = bb[TYPE + WQ]
    line = enemy & (
        (DIAG[s] & (queens | bb[TYPE + WB])) | (ORTH[s] & (queens | bb[TYPE + WR]))
    )
    while line:
        t = lowest_set_bit(line)
        if not (BETWEEN[s, t] & occupied):
            return True
        line &= line - np.uint64(1)
    return False


@fixed((int32[::1], int64, int64))
def attacked(st, sq, by):
    bb = st.view(np.uint64)
    return threatened(st, sq, by, bb[COLOUR + by], bb[COLOUR] | bb[COLOUR + 1])


@njit(cache=False, nogil=True, error_model="numpy")
def in_check(bd, st):
    side = st[ST_SIDE]
    ksq = st[ST_KSQ_W] if side == WHITE else st[ST_KSQ_B]
    return attacked(st, ksq, side ^ 1)


# --- hashing -------------------------------------------------------------------------------------
@fixed((int8[::1], int32[::1]))
def compute_hash(bd, st):
    h = np.int64(0)
    for s in range(64):
        sq = SQ120[s]
        p = bd[sq]
        if p != EMPTY:
            h ^= Z_PIECE[p, sq]
    h ^= Z_CASTLE[st[ST_CASTLE]]
    ep = st[ST_EP]
    if ep != 0:
        # only hash ep if a capture is actually possible
        if st[ST_SIDE] == WHITE:
            if bd[ep - 11] == WP or bd[ep - 9] == WP:
                h ^= Z_EP[ep]
        else:
            if bd[ep + 11] == BP or bd[ep + 9] == BP:
                h ^= Z_EP[ep]
    if st[ST_SIDE] == BLACK:
        h ^= Z_SIDE
    return h


# --- move generation ------------------------------------------------------------------------------
@fixed((int8[::1], int32[::1], int32[::1], boolean))
def gen_moves(bd, st, mv, captures_only):
    """Pseudo-legal moves into mv[0:n]; returns n. Captures-only also yields promotions."""
    n = 0
    side = st[ST_SIDE]
    ep = st[ST_EP]
    if side == WHITE:
        lo = 1
        elo = 7
        ehi = 12
        fwd = 10
        prom_lo = 81
        prom_hi = 88
        dbl_lo = 31
        dbl_hi = 38
        c1 = CASTLE_WK
        c2 = CASTLE_WQ
        ksq0 = 25
        rook = WR
    else:
        lo = 7
        elo = 1
        ehi = 6
        fwd = -10
        prom_lo = 31
        prom_hi = 38
        dbl_lo = 81
        dbl_hi = 88
        c1 = CASTLE_BK
        c2 = CASTLE_BQ
        ksq0 = 95
        rook = BR
    bb = st.view(np.uint64)
    pieces = bb[COLOUR + side]
    own = pieces
    enemy = bb[COLOUR + (side ^ 1)]
    occupied = pieces | enemy
    targets = enemy if captures_only else ~pieces
    if captures_only:
        # Pass over the pawns that can neither capture nor promote.
        aim = enemy | BIT[ep]
        if side == WHITE:
            useful = (
                ((aim >> np.uint64(7)) & np.uint64(0xFEFEFEFEFEFEFEFE))
                | ((aim >> np.uint64(9)) & np.uint64(0x7F7F7F7F7F7F7F7F))
                | np.uint64(0x00FF000000000000)
            )
        else:
            useful = (
                ((aim << np.uint64(7)) & np.uint64(0x7F7F7F7F7F7F7F7F))
                | ((aim << np.uint64(9)) & np.uint64(0xFEFEFEFEFEFEFEFE))
                | np.uint64(0x000000000000FF00)
            )
        pieces &= ~bb[TYPE + WP] | useful
    quiet = int64(not captures_only)
    while pieces != 0:
        sq = SQ120[lowest_set_bit(pieces)]
        pieces &= pieces - np.uint64(1)
        pt = bd[sq] - lo + 1
        if pt == 1:
            t = sq + fwd
            is_prom = sq >= prom_lo and sq <= prom_hi
            if is_prom:
                if bd[t] == EMPTY:
                    for pr in range(5, 1, -1):
                        mv[n] = sq | (t << 7) | (pr << 14)
                        n += 1
                for k in range(2):
                    t = sq + fwd + (1 if k == 0 else -1)
                    q = bd[t]
                    if q >= elo and q <= ehi:
                        for pr in range(5, 1, -1):
                            mv[n] = sq | (t << 7) | (pr << 14) | F_CAPTURE
                            n += 1
                continue
            # Always write the move and count it only when it exists.
            free = quiet & int64(bd[t] == EMPTY)
            mv[n] = sq | (t << 7)
            n += free
            mv[n] = sq | ((t + fwd) << 7) | F_DOUBLE
            n += (
                free
                & int64(sq >= dbl_lo)
                & int64(sq <= dbl_hi)
                & int64(bd[t + fwd] == EMPTY)
            )
            for k in range(2):
                u = t + 1 - 2 * k
                q = bd[u]
                passing = int64(u == ep) & int64(q == EMPTY)
                mv[n] = sq | (u << 7) | F_CAPTURE | (passing * F_EP)
                n += (int64(q >= elo) & int64(q <= ehi)) | passing
        elif pt == 2 or pt == 6:
            s = SQ64[sq]
            moves = (JUMPS[s] if pt == 2 else STEPS[s]) & targets
            # Mailbox offset order matches increasing square number.
            while moves:
                t = SQ120[lowest_set_bit(moves)]
                mv[n] = sq | (t << 7) | (F_CAPTURE if enemy & BIT[t] else 0)
                n += 1
                moves &= moves - np.uint64(1)
            if pt == 6 and not captures_only and sq == ksq0:
                c = st[ST_CASTLE]
                if (
                    (c & c1)
                    and bd[sq + 1] == EMPTY
                    and bd[sq + 2] == EMPTY
                    and bd[sq + 3] == rook
                ):
                    if (
                        not attacked(st, sq, side ^ 1)
                        and not attacked(st, sq + 1, side ^ 1)
                        and not attacked(st, sq + 2, side ^ 1)
                    ):
                        mv[n] = sq | ((sq + 2) << 7) | F_CASTLE
                        n += 1
                if (
                    (c & c2)
                    and bd[sq - 1] == EMPTY
                    and bd[sq - 2] == EMPTY
                    and bd[sq - 3] == EMPTY
                    and bd[sq - 4] == rook
                ):
                    if (
                        not attacked(st, sq, side ^ 1)
                        and not attacked(st, sq - 1, side ^ 1)
                        and not attacked(st, sq - 2, side ^ 1)
                    ):
                        mv[n] = sq | ((sq - 2) << 7) | F_CASTLE
                        n += 1
        else:
            if captures_only:
                # Most sliders have at most one opposing piece on their
                # lines. Fall through for multiple targets to keep ray order.
                s = SQ64[sq]
                hits = enemy & (
                    DIAG[s] if pt == 3 else (ORTH[s] if pt == 4 else DIAG[s] | ORTH[s])
                )
                if not hits:
                    continue
                if not (hits & (hits - np.uint64(1))):
                    j = lowest_set_bit(hits)
                    if not (BETWEEN[s, j] & occupied):
                        mv[n] = sq | (SQ120[j] << 7) | F_CAPTURE
                        n += 1
                    continue
            d0 = 0 if pt == 3 else (4 if pt == 4 else 0)
            d1 = 4 if pt == 3 else 8
            s = SQ64[sq]
            for i in range(d0, d1):
                line = ray_reach(RAYS[8 * s + i], RAY_UP[i], occupied)
                last = _bit_count(line) - 1
                hit = int64((line & enemy) != 0)
                if captures_only:
                    mv[n] = RAY_MOVES[64 * s + 8 * i + (last & 7)] | F_CAPTURE
                    n += hit
                else:
                    _put_ray(
                        mv, n, RAY_MOVES, 64 * s + 8 * i, last, hit * F_CAPTURE
                    )
                    n += last + 1 - int64((line & own) != 0)
    return n


# --- make / unmake ---------------------------------------------------------------------------------
@fixed((int8[::1], int32[::1], int32[:, ::1], int32))
def unmake_move(bd, st, undo, m):
    ply = st[ST_PLY] - 1
    st[ST_PLY] = ply
    fr = m & M_FROM
    to = (m & M_TO) >> 7
    promo = (m & M_PROMO) >> 14
    side = st[ST_SIDE] ^ 1
    st[ST_SIDE] = side
    cap = undo[ply, 0]
    st[ST_CASTLE] = undo[ply, 1]
    st[ST_EP] = undo[ply, 2]
    st[ST_HALF] = undo[ply, 3]
    st[ST_PAWN_KEY] = undo[ply, 4]
    for word in range(16):
        st[ST_OCCUPANCY + word] = undo[ply, 6 + word]

    p = bd[to]
    if promo:
        p = WP if side == WHITE else BP
    bd[fr] = p
    bd[to] = EMPTY
    if m & F_EP:
        csq = to - 10 if side == WHITE else to + 10
        bd[csq] = cap
    elif cap != EMPTY:
        bd[to] = cap

    if m & F_CASTLE:
        if to == 27:
            bd[28] = WR
            bd[26] = EMPTY
        elif to == 23:
            bd[21] = WR
            bd[24] = EMPTY
        elif to == 97:
            bd[98] = BR
            bd[96] = EMPTY
        else:
            bd[91] = BR
            bd[94] = EMPTY
    if p == WK:
        st[ST_KSQ_W] = fr
    elif p == BK:
        st[ST_KSQ_B] = fr


@fixed((int8[::1], int32[::1], int32[:, ::1], int64[::1], int32))
def make_move(bd, st, undo, hs, m):
    """Apply move m. Returns False (and leaves position restored) if it leaves own king in check."""
    ply = st[ST_PLY]
    fr = m & M_FROM
    to = (m & M_TO) >> 7
    promo = (m & M_PROMO) >> 14
    side = st[ST_SIDE]
    p = bd[fr]
    cap = bd[to]
    h = hs[st[ST_HISTLEN] + ply]

    bb = st.view(np.uint64)
    ours = COLOUR + side
    theirs = COLOUR + (side ^ 1)
    moving = BIT[fr] | BIT[to]
    friendly = bb[ours] ^ moving
    if m & F_CASTLE:
        friendly ^= CASTLE_ROOK[to]
    victim = to
    if m & F_EP:
        victim += -10 if side == WHITE else 10
    enemy = bb[theirs] & ~BIT[victim]
    ksq = to if p == WK or p == BK else st[ST_KSQ_W + side]
    if threatened(st, ksq, side ^ 1, enemy, friendly | enemy):
        return False

    undo[ply, 0] = cap
    undo[ply, 1] = st[ST_CASTLE]
    undo[ply, 2] = st[ST_EP]
    undo[ply, 3] = st[ST_HALF]
    pawn_key = st[ST_PAWN_KEY]
    undo[ply, 4] = pawn_key
    for word in range(16):
        undo[ply, 6 + word] = st[ST_OCCUPANCY + word]
    bb[ours] = friendly
    bb[theirs] = enemy
    # XOR also handles captures by a piece of the same type.
    bb[TYPE + PIECE_TYPE[p]] ^= moving
    if promo:
        bb[TYPE + WP] ^= BIT[to]
        bb[TYPE + promo] ^= BIT[to]

    h ^= Z_CASTLE[st[ST_CASTLE]]
    ep = st[ST_EP]
    if ep != 0:
        if side == WHITE:
            if bd[ep - 11] == WP or bd[ep - 9] == WP:
                h ^= Z_EP[ep]
        else:
            if bd[ep + 11] == BP or bd[ep + 9] == BP:
                h ^= Z_EP[ep]

    st[ST_HALF] += 1
    if m & F_EP:
        csq = to - 10 if side == WHITE else to + 10
        captured_key = Z_PIECE[bd[csq], csq]
        h ^= captured_key
        pawn_key ^= captured_key & PAWN_KEY_MASK
        bd[csq] = EMPTY
        bb[TYPE + WP] ^= BIT[csq]
        undo[ply, 0] = BP if side == WHITE else WP
    elif cap != EMPTY:
        bb[TYPE + PIECE_TYPE[cap]] ^= BIT[to]
        captured_key = Z_PIECE[cap, to]
        h ^= captured_key
        if cap == WP or cap == BP:
            pawn_key ^= captured_key & PAWN_KEY_MASK
        st[ST_HALF] = 0

    bd[fr] = EMPTY
    from_key = Z_PIECE[p, fr]
    h ^= from_key
    if p == WP or p == BP:
        st[ST_HALF] = 0
        pawn_key ^= from_key & PAWN_KEY_MASK
        if not promo:
            pawn_key ^= Z_PIECE[p, to] & PAWN_KEY_MASK
    st[ST_PAWN_KEY] = pawn_key
    if promo:
        np_ = promo if side == WHITE else promo + 6
        bd[to] = np_
        h ^= Z_PIECE[np_, to]
    else:
        bd[to] = p
        h ^= Z_PIECE[p, to]

    if m & F_CASTLE:
        bb[TYPE + WR] ^= CASTLE_ROOK[to]
        if to == 27:
            bd[28] = EMPTY
            bd[26] = WR
            h ^= Z_PIECE[WR, 28] ^ Z_PIECE[WR, 26]
        elif to == 23:
            bd[21] = EMPTY
            bd[24] = WR
            h ^= Z_PIECE[WR, 21] ^ Z_PIECE[WR, 24]
        elif to == 97:
            bd[98] = EMPTY
            bd[96] = BR
            h ^= Z_PIECE[BR, 98] ^ Z_PIECE[BR, 96]
        else:
            bd[91] = EMPTY
            bd[94] = BR
            h ^= Z_PIECE[BR, 91] ^ Z_PIECE[BR, 94]

    if p == WK:
        st[ST_KSQ_W] = to
    elif p == BK:
        st[ST_KSQ_B] = to

    st[ST_CASTLE] &= CASTLE_MASK[fr] & CASTLE_MASK[to]
    h ^= Z_CASTLE[st[ST_CASTLE]]

    if m & F_DOUBLE:
        st[ST_EP] = (fr + to) >> 1
        nep = st[ST_EP]
        if side == WHITE:
            if bd[nep + 11] == BP or bd[nep + 9] == BP:
                h ^= Z_EP[nep]
        else:
            if bd[nep - 11] == WP or bd[nep - 9] == WP:
                h ^= Z_EP[nep]
    else:
        st[ST_EP] = 0

    st[ST_SIDE] = side ^ 1
    h ^= Z_SIDE
    st[ST_PLY] = ply + 1
    hs[st[ST_HISTLEN] + ply + 1] = h

    return True


@fixed((int8[::1], int32[::1], int32[:, ::1], int64[::1]))
def make_null(bd, st, undo, hs):
    ply = st[ST_PLY]
    undo[ply, 2] = st[ST_EP]
    undo[ply, 3] = st[ST_HALF]
    h = hs[st[ST_HISTLEN] + ply]
    ep = st[ST_EP]
    if ep != 0:
        if st[ST_SIDE] == WHITE:
            if bd[ep - 11] == WP or bd[ep - 9] == WP:
                h ^= Z_EP[ep]
        else:
            if bd[ep + 11] == BP or bd[ep + 9] == BP:
                h ^= Z_EP[ep]
    st[ST_EP] = 0
    st[ST_SIDE] ^= 1
    st[ST_PLY] = ply + 1
    hs[st[ST_HISTLEN] + ply + 1] = h ^ Z_SIDE


@fixed((int32[::1], int32[:, ::1]))
def unmake_null(st, undo):
    ply = st[ST_PLY] - 1
    st[ST_PLY] = ply
    st[ST_EP] = undo[ply, 2]
    st[ST_HALF] = undo[ply, 3]
    st[ST_SIDE] ^= 1


@njit(cache=False, nogil=True, error_model="numpy")
def perft(bd, st, undo, hs, depth, mvbuf):
    if depth == 0:
        return 1
    ply = st[ST_PLY]
    n = gen_moves(bd, st, mvbuf[ply], False)
    total = 0
    for i in range(n):
        m = mvbuf[ply, i]
        if make_move(bd, st, undo, hs, m):
            total += perft(bd, st, undo, hs, depth - 1, mvbuf)
            unmake_move(bd, st, undo, m)
    return total

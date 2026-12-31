"""Original residual NNUE adapter. Deferred feature deltas; direct integer head.

The board/search infrastructure is adapted from the user's supplied Fable.
No third-party engine source is included or translated.
"""

import numpy as np
import os
import netconfig
import zwide

# The network files say which second layer they need. Older ones name no units: 8 and no third layer.
# With AVX-512 the general head is the faster one for the older files too. The integers are the same.
if zwide.PLAIN8 and not zwide.WIDE:
    from zdense import output, pack, STRIDE
else:
    from zwide import output, pack, STRIDE
from llvmlite import binding, ir
from numba import config, types
from numba.extending import intrinsic
from numba import njit, int8, int16, int32, int64, float64, uint64
from zboard import (
    fixed,
    MAX_PLY,
    lowest_set_bit,
    _bit_count,
    COLOUR,
    TYPE,
    ST_OCCUPANCY,
    SQ120,
    SQ64,
    EMPTY,
    ST_SIDE,
    ST_HALF,
    ST_KSQ_W,
    ST_KSQ_B,
    WHITE,
    BLACK,
    M_FROM,
    M_TO,
    M_PROMO,
    F_EP,
    F_CASTLE,
    PIECE_TYPE,
    PIECE_VAL,
)
from sl_spec import MG, EG, PHASE, QA, QB, CP_SCALE

CACHE_CHAINS = os.environ.get("SAGE_STAGE3_CACHE_CHAINS", "1") == "1"
MOPUP_ENABLED = os.environ.get("SAGE_STAGE3E_MOPUP", "1") == "1"
MOPUP_MAX_PIECES = 6
MOPUP_MIN_MATERIAL = 500
MOPUP_EDGE_WEIGHT = 16
MOPUP_KING_WEIGHT = 8
META_COUNT_UNIT = 1 << 16
META_MAJOR_UNIT = 1 << 20
MOPUP_GEOM = np.zeros((64, 64), np.int16)
for _wk in range(64):
    _wf = _wk & 7
    _wr = _wk >> 3
    for _lk in range(64):
        _lf = _lk & 7
        _lr = _lk >> 3
        _edge = 3 - min(_lf, 7 - _lf, _lr, 7 - _lr)
        _dist = max(abs(_wf - _lf), abs(_wr - _lr))
        MOPUP_GEOM[_wk, _lk] = (
            _edge * MOPUP_EDGE_WEIGHT + max(0, 7 - _dist) * MOPUP_KING_WEIGHT
        )
TBL_MG = np.zeros((13, 64), np.int32)
TBL_EG = np.zeros((13, 64), np.int32)
for p in range(1, 13):
    TBL_MG[p] = MG[(p - 1) * 64 : p * 64]
    TBL_EG[p] = EG[(p - 1) * 64 : p * 64]

from netconfig import H, N, VARIANT, BYTE, GATE, SUB, AROWS

assert VARIANT == 3  # compare() reads the states of this layout only

KING_REGION = np.array([2 * (sq >> 4) + ((sq & 7) >> 2) for sq in range(64)], np.int64)


@fixed((int64, int64))
def region(sq, nb):
    return 0 if nb == 1 else KING_REGION[sq]


# Inputs. Each piece uses one row for its king region (8 x 768) and, unless it is neither defended
# nor attacked, one row shared by all regions for its state:
#   3 * own defence {0 none, 1 piece, 2 pawn} + enemy attack {0 none, 1 piece, 2 pawn}
# States come from whole-board attack sets, so a node is updated by comparing its bitboards with
# those of the nearest evaluated ancestor. Nothing is recorded per move.
STATE_BYTE = AROWS * H * 2
WORDS = 16  # occupancy, attacks, pawn attacks, four optional state masks
PAIR = np.zeros(
    (13, 64), np.int32
)  # placement row seen by White | seen by Black << 15, no king region
for _p in range(1, 13):
    for _s in range(64):
        PAIR[_p, _s] = ((_p - 1) * 64 + _s) | ((((_p + 5) % 12) * 64 + (_s ^ 56)) << 15)
U = np.uint64
NA = U(0xFEFEFEFEFEFEFEFE)
NH = U(0x7F7F7F7F7F7F7F7F)
NAB = U(0xFCFCFCFCFCFCFCFC)
NGH = U(0x3F3F3F3F3F3F3F3F)
FULL = U(0xFFFFFFFFFFFFFFFF)


@njit(cache=False, inline="always")
def up(g, e, s, edge):
    # Slide towards higher squares through empty squares. The first blocker is included.
    e &= edge
    one = U(s)
    two = U(2 * s)
    four = U(4 * s)
    g |= e & (g << one)
    e &= e << one
    g |= e & (g << two)
    e &= e << two
    g |= e & (g << four)
    return (g << one) & edge


@njit(cache=False, inline="always")
def down(g, e, s, edge):
    e &= edge
    one = U(s)
    two = U(2 * s)
    four = U(4 * s)
    g |= e & (g >> one)
    e &= e >> one
    g |= e & (g >> two)
    e &= e >> two
    g |= e & (g >> four)
    return (g >> one) & edge


@njit(cache=False, inline="always")
def reach(n, bq, rq, k, e):
    a = (
        ((n << U(17)) & NA)
        | ((n << U(15)) & NH)
        | ((n << U(10)) & NAB)
        | ((n << U(6)) & NGH)
    )
    a |= (
        ((n >> U(17)) & NH)
        | ((n >> U(15)) & NA)
        | ((n >> U(10)) & NGH)
        | ((n >> U(6)) & NAB)
    )
    q = k | ((k << U(1)) & NA) | ((k >> U(1)) & NH)
    a |= (q | (q << U(8)) | (q >> U(8))) & ~k
    a |= (
        up(rq, e, 8, FULL)
        | down(rq, e, 8, FULL)
        | up(rq, e, 1, NA)
        | down(rq, e, 1, NH)
    )
    a |= up(bq, e, 9, NA) | down(bq, e, 7, NA) | up(bq, e, 7, NH) | down(bq, e, 9, NH)
    return a


@intrinsic
def _slides(ctx, diagonal, straight, empty):
    """Squares reached by sliders, first blockers included: (diagonal, straight).
    The same fills as up() and down() with one direction in each 64-bit lane. Rotation serves
    both signs of a shift, so the masks also stop the wrap from the last rank to the first."""

    def emit(context, b, signature, args):
        i32, i64 = ir.IntType(32), ir.IntType(64)
        vec, half = ir.VectorType(i64, 8), ir.VectorType(i64, 4)
        steps = [9, 7, -9, -7, 8, 1, -8, -1]
        a_file, h_file = 0x0101010101010101, 0x8080808080808080
        first, last, full = 0xFF, 0xFF << 56, 2**64 - 1
        edge = []
        for d in steps:
            stop = 0 if d == 1 or d == -1 else (first if d > 0 else last)
            if d in (9, 1, -7):
                stop |= a_file
            if d in (7, -9, -1):
                stop |= h_file
            edge.append(full & ~stop)
        edge = ir.Constant(vec, edge)
        name = "llvm.fshl.v8i64"
        rotate = b.module.globals.get(name) or ir.Function(
            b.module, ir.FunctionType(vec, [vec] * 3), name=name
        )

        def turn(x, times):
            by = ir.Constant(vec, [(d * times) % 64 for d in steps])
            return b.call(rotate, [x, x, by])

        none = ir.Constant(vec, ir.Undefined)
        two = b.insert_element(none, args[0], i32(0))
        two = b.insert_element(two, args[1], i32(1))
        g = b.shuffle_vector(two, none, ir.Constant(vec_i32, [0] * 4 + [1] * 4))
        e = b.insert_element(none, args[2], i32(0))
        e = b.shuffle_vector(e, none, ir.Constant(vec_i32, [0] * 8))
        e = b.and_(e, edge)
        g = b.or_(g, b.and_(e, turn(g, 1)))
        e = b.and_(e, turn(e, 1))
        g = b.or_(g, b.and_(e, turn(g, 2)))
        e = b.and_(e, turn(e, 2))
        g = b.or_(g, b.and_(e, turn(g, 4)))
        g = b.and_(turn(g, 1), edge)
        name = "llvm.vector.reduce.or.v4i64"
        reduce = b.module.globals.get(name) or ir.Function(
            b.module, ir.FunctionType(i64, [half]), name=name
        )
        quarter = ir.VectorType(i32, 4)
        parts = [
            b.call(
                reduce, [b.shuffle_vector(g, none, ir.Constant(quarter, list(range(k, k + 4))))]
            )
            for k in (0, 4)
        ]
        return context.make_tuple(b, signature.return_type, parts)

    vec_i32 = ir.VectorType(ir.IntType(32), 8)
    return types.UniTuple(uint64, 2)(uint64, uint64, uint64), emit


@fixed((uint64[::1],))
def fill_sets(w):
    """Occupancy is given. Add attack and variant-specific masks."""
    white = w[0]
    black = w[1]
    e = ~(white | black)
    pw = w[2] & white
    pb = w[2] & black
    w[10] = ((pw << U(7)) & NH) | ((pw << U(9)) & NA)
    w[11] = ((pb >> U(9)) & NH) | ((pb >> U(7)) & NA)
    if VARIANT == 3:
        for c in range(2):
            own = w[c]
            bishops, rooks = _slides(w[4] & own, w[5] & own, e)
            queen1, queen2 = _slides(w[6] & own, w[6] & own, e)
            w[12 + c] = bishops | reach(w[3] & own, U(0), U(0), U(0), e)
            w[14 + c] = rooks
            w[8 + c] = (
                w[10 + c]
                | w[12 + c]
                | rooks
                | queen1
                | queen2
                | reach(U(0), U(0), U(0), w[7] & own, e)
            )
        return
    bq = w[4] | w[6]
    rq = w[5] | w[6]
    w[8] = w[10] | reach(w[3] & white, bq & white, rq & white, w[7] & white, e)
    w[9] = w[11] | reach(w[3] & black, bq & black, rq & black, w[7] & black, e)
    for i in range(12, 16):
        w[i] = U(0)
    if VARIANT == 4:
        a = pw | ((pw << U(1)) & NA) | ((pw >> U(1)) & NH)
        b = pb | ((pb << U(1)) & NA) | ((pb >> U(1)) & NH)
        a <<= U(8)
        a |= a << U(8)
        a |= a << U(16)
        a |= a << U(32)
        b >>= U(8)
        b |= b >> U(8)
        b |= b >> U(16)
        b |= b >> U(32)
        w[12] = pb & ~a
        w[13] = pw & ~b
    if VARIANT == 5:
        for c in range(2):
            d = bq & w[c]
            r = rq & w[c]
            transparent = e | (w[1 - c] & ~(w[2] | w[7]))
            ordinary = reach(U(0), d, r, U(0), e)
            w[12 + c] = reach(U(0), d, r, U(0), transparent) & ~ordinary


@njit(cache=False, inline="always")
def sets(acc, node):
    return acc[node, 0, ACC_SETS : ACC_SETS + 2 * WORDS].view(np.uint64)


# Channels fill H/2 int32 cells. The masks and delta scratch precede metadata at H.
ACC_SETS = H // 2 + 16  # on a cache line
CACHE = MAX_PLY + 2  # sixteen more accumulator nodes: side, king region
ACC_LIST = (
    H // 2 + 48
)  # four lists of 64 row pairs in the White row, absolute rows in the Black row


@njit(cache=False, inline="always")
def state_of(w, x, black):
    a = 0
    if w[10 + black] & x:
        a = 6
    elif w[8 + black] & x:
        a = 3
    if VARIANT == 3:
        a = (a // 3) * 5
        if w[11 - black] & x:
            return a + 4
        if w[13 - black] & x:
            return a + 3
        if w[15 - black] & x:
            return a + 2
    if VARIANT >= 4 and w[13 - black] & x:
        a += 9
    if w[11 - black] & x:
        return a + 2
    if w[9 - black] & x:
        return a + 1
    return a


@njit(cache=False, inline="always")
def piece_of(w, x):
    for t in range(2, 7):
        if w[t] & x:
            return t - 1 + (6 if w[1] & x else 0)
    return 12 if w[1] & x else 6


@njit(cache=False, inline="always")
def bit(w, sq):
    return int64((w >> U(sq)) & U(1))


@njit(cache=False, inline="always")
def state_planes(w):
    """The states of all pieces of a VARIANT 3 node as bit planes: own defence (piece, pawn)
    and enemy attack in binary. state_of gives the same number for a single piece."""
    x = w[0]
    y = w[1]
    pawn = (w[11] & x) | (w[10] & y)
    minor = (w[13] & x) | (w[12] & y)
    rook = (w[15] & x) | (w[14] & y)
    some = (w[9] & x) | (w[8] & y)
    return (
        (w[8] & x) | (w[9] & y),
        (w[10] & x) | (w[11] & y),
        pawn,
        ~pawn & (minor | rook),
        ~pawn & (minor | (some & ~rook)),
    )


@njit(cache=False, inline="always")
def plane_state(p, sq):
    return (
        5 * (bit(p[0], sq) + bit(p[1], sq))
        + 4 * bit(p[2], sq)
        + 2 * bit(p[3], sq)
        + bit(p[4], sq)
    )


def _has(feature):
    # Only for the processor numba compiles for, and never when that is overridden.
    if config.CPU_NAME is not None or config.CPU_FEATURES is not None:
        return False
    try:
        return bool(binding.get_host_cpu_features().get(feature, False))
    except RuntimeError:
        return False


PACKED = _has("avx512vbmi2") and _has("avx512bw") and os.environ.get("SAGE_PACKED") != "0"


@intrinsic(prefer_literal=True)
def _pack_rows(ctx, out, at, chosen, t0, t1, t2, black, own, own_pawn, e2, e1, e0):
    """Row pairs of the chosen squares, in order, from out[at]. The masks give the piece type
    and the state in binary. Without a state (own is the literal 0) the pair is the placement
    row. AVX-512 VBMI2: one byte a square, squares packed together, then 16 rows at a time."""
    n = types.uint64
    plain = isinstance(own, types.Literal)
    sig = types.void(out, types.int64, *[n] * 5, own if plain else n, *[n] * 4)

    def emit(context, b, signature, args):
        i1, i8, i32, i64 = (ir.IntType(k) for k in (1, 8, 32, 64))
        bytes_, bits = ir.VectorType(i8, 64), ir.VectorType(i1, 64)
        rows, few = ir.VectorType(i32, 16), ir.VectorType(i8, 16)
        data = context.make_array(signature.args[0])(context, b, value=args[0]).data
        data = b.gep(data, [args[1]])
        zero = ir.Constant(bytes_, [0] * 64)

        def call(name, result, values):
            f = b.module.globals.get(name) or ir.Function(
                b.module, ir.FunctionType(result, [v.type for v in values]), name=name
            )
            return b.call(f, values)

        def number(pairs):
            v = zero
            for mask, weight in pairs:
                m = b.bitcast(mask, bits)
                v = b.select(m, b.add(v, ir.Constant(bytes_, [weight] * 64)), v)
            return v

        chosen = args[2]
        want = b.bitcast(chosen, bits)
        parts = [
            ir.Constant(bytes_, list(range(64))),
            number(zip(args[3:7], (1, 2, 4, 8))),
        ]
        if not plain:
            parts.append(number(zip(args[7:12], (5, 5, 4, 2, 1))))
        store = []
        for v in parts:
            v = call("llvm.x86.avx512.mask.compress.v64i8", bytes_, [v, zero, want])
            with b.goto_entry_block():
                slot = b.alloca(bytes_)
                slot.align = 64
            b.store(v, slot, align=64)
            store.append(b.bitcast(slot, i8.as_pointer()))
        count = call("llvm.ctpop.i64", i64, [chosen])

        def look_up(table, v):
            table = ir.Constant(rows, [x & 0xFFFFFFFF for x in table])
            return call("llvm.x86.avx512.permvar.si.512", rows, [table, v])

        piece = [0] * 16
        for t in range(1, 7):
            piece[t] = (t - 1) * 64 + (((t + 5) * 64) << 15)
            piece[8 + t] = (t + 5) * 64 + (((t - 1) * 64) << 15)
        state = [(t - 1) * 768 * 32769 for t in range(16)]
        before = b.block
        loop = b.append_basic_block("rows")
        after = b.append_basic_block("packed")
        b.cbranch(b.icmp_signed(">", count, i64(0)), loop, after)
        b.position_at_end(loop)
        k = b.phi(i64)
        load = lambda j: b.zext(
            b.load(b.bitcast(b.gep(store[j], [k]), few.as_pointer()), align=1), rows
        )
        sq = load(0)
        flip = b.xor(sq, ir.Constant(rows, [56] * 16))
        v = b.add(sq, b.shl(flip, ir.Constant(rows, [15] * 16)))
        v = b.add(v, look_up(piece, load(1)))
        if not plain:
            v = b.add(v, look_up(state, load(2)))
        b.store(v, b.bitcast(b.gep(data, [k]), rows.as_pointer()), align=4)
        k2 = b.add(k, i64(16))
        k.add_incoming(i64(0), before)
        k.add_incoming(k2, loop)
        b.cbranch(b.icmp_signed("<", k2, count), loop, after)
        b.position_at_end(after)
        return context.get_dummy_value()

    return sig, emit


@fixed((int32[:, :, ::1], int64, int64))
def compare(acc, old, new):
    """Row changes from node old to node new. Returns counts packed in bytes. Only pieces
    whose state differs are visited."""
    a = sets(acc, old)
    b = sets(acc, new)
    L = acc[new, 0]
    d = U(0)
    for k in range(8):
        d |= a[k] ^ b[k]
    pa = state_planes(a)
    pb = state_planes(b)
    s = (
        (pa[0] ^ pb[0])
        | (pa[1] ^ pb[1])
        | (pa[2] ^ pb[2])
        | (pa[3] ^ pb[3])
        | (pa[4] ^ pb[4])
    )
    s &= (b[0] | b[1]) & ~d
    n0 = 0
    n1 = 0
    n2 = 0
    n3 = 0
    oa = a[0] | a[1]
    ob = b[0] | b[1]
    # Piece types 1 to 6 as three bit planes.
    a0 = a[2] | a[4] | a[6]
    a1 = a[3] | a[4] | a[7]
    a2 = a[5] | a[6] | a[7]
    b0 = b[2] | b[4] | b[6]
    b1 = b[3] | b[4] | b[7]
    b2 = b[5] | b[6] | b[7]
    if PACKED:
        w = d & oa
        x = d & ob
        n0 = _bit_count(w)
        n1 = _bit_count(x)
        if n0 >= 30 or n1 >= 30:
            return -1
        # The first four planes are zero together exactly when the state is.
        y = (d | s) & (pa[0] | pa[2] | pa[3] | pa[4])
        z = (d | s) & (pb[0] | pb[2] | pb[3] | pb[4])
        _pack_rows(L, ACC_LIST, w, a0, a1, a2, a[1], 0, U(0), U(0), U(0), U(0))
        _pack_rows(L, ACC_LIST + 64, x, b0, b1, b2, b[1], 0, U(0), U(0), U(0), U(0))
        _pack_rows(
            L, ACC_LIST + 128, y, a0, a1, a2, a[1], pa[0], pa[1], pa[2], pa[3], pa[4]
        )
        _pack_rows(
            L, ACC_LIST + 192, z, b0, b1, b2, b[1], pb[0], pb[1], pb[2], pb[3], pb[4]
        )
        return n0 | (n1 << 8) | (_bit_count(y) << 16) | (_bit_count(z) << 24)
    # Entries are always written and only counted when needed: the choice is close to random.
    # PAIR[0] is never counted.
    while d:
        sq = lowest_set_bit(d)
        d &= d - U(1)
        here = bit(oa, sq)
        q = PAIR[
            bit(a0, sq) + 2 * bit(a1, sq) + 4 * bit(a2, sq) + 6 * bit(a[1], sq), sq
        ]
        t = plane_state(pa, sq)
        L[ACC_LIST + n0] = q
        n0 += here
        L[ACC_LIST + 128 + n2] = q + (t - 1) * 768 * 32769
        n2 += int(t != 0)
        here = bit(ob, sq)
        q = PAIR[
            bit(b0, sq) + 2 * bit(b1, sq) + 4 * bit(b2, sq) + 6 * bit(b[1], sq), sq
        ]
        t = plane_state(pb, sq)
        L[ACC_LIST + 64 + n1] = q
        n1 += here
        L[ACC_LIST + 192 + n3] = q + (t - 1) * 768 * 32769
        n3 += int(t != 0)
        if n0 >= 30 or n1 >= 30:
            return -1
    while s:
        sq = lowest_set_bit(s)
        s &= s - U(1)
        q = PAIR[
            bit(b0, sq) + 2 * bit(b1, sq) + 4 * bit(b2, sq) + 6 * bit(b[1], sq), sq
        ]
        t = plane_state(pa, sq)
        u = plane_state(pb, sq)
        L[ACC_LIST + 128 + n2] = q + (t - 1) * 768 * 32769
        n2 += int(t != 0)
        L[ACC_LIST + 192 + n3] = q + (u - 1) * 768 * 32769
        n3 += int(u != 0)
    return n0 | (n1 << 8) | (n2 << 16) | (n3 << 24)


# Channels held in registers at a time: 16 registers of 64 bytes, or 8 of 32 without AVX-512.
LANES, REGS = (32, 16) if _has("avx512bw") else (16, 8)
TILE = LANES * REGS
AHEAD = int(os.environ.get("SAGE_AHEAD", "0"))  # blocks of TILE channels to fetch early


@intrinsic(prefer_literal=True)
def _block(ctx, dst, src, at, table, origin, stride, rows, nsub, nadd, narrow, extra, ssub, sadd):
    """TILE channels in registers: dst[at:] = src[at:] - rows[0:nsub] + rows[nsub:nsub+nadd],
    then the same with the byte rows listed from rows[64], which start at byte `extra`."""
    n = types.int64
    sig = types.void(dst, src, n, table, n, n, rows, n, n, narrow, n, n, n)
    small = narrow.literal_value if hasattr(narrow, "literal_value") else None
    if small is None:
        raise TypeError("literal width flag")

    def emit(context, b, signature, arguments):
        i8, i16, i64 = ir.IntType(8), ir.IntType(16), ir.IntType(64)
        words, bytes_ = ir.VectorType(i16, LANES), ir.VectorType(i8, LANES)
        data = lambda k: (
            context.make_array(signature.args[k])(context, b, value=arguments[k]).data
        )
        d, s, w, r = data(0), data(1), data(3), data(6)
        at, origin, stride, nsub, nadd = (arguments[k] for k in (2, 4, 5, 7, 8))
        extra, ssub, sadd = arguments[10:]
        ptr = lambda base, k: b.bitcast(b.gep(base, [k]), words.as_pointer())
        i32 = ir.IntType(32)

        def fetch(q):
            name = "llvm.prefetch.p0"
            f = b.module.globals.get(name) or ir.Function(
                b.module, ir.FunctionType(ir.VoidType(), [q.type, i32, i32, i32]), name=name
            )
            b.call(f, [q, i32(0), i32(3), i32(1)])

        def row_part(x, j, narrow_row):
            k = b.add(x, i64(LANES * j))
            if not narrow_row:
                return b.load(ptr(w, k), align=2)
            p = b.gep(b.bitcast(w, i8.as_pointer()), [k])
            return b.sext(b.load(b.bitcast(p, bytes_.as_pointer()), align=1), words)

        def apply(v, op, start, count, base, width, narrow_row):
            """v = op(v, row) for rows[start : start + count]."""
            before = b.block
            loop = b.append_basic_block("rows")
            after = b.append_basic_block("after")
            b.cbranch(b.icmp_signed(">", count, i64(0)), loop, after)
            b.position_at_end(loop)
            i = b.phi(i64)
            old = [b.phi(words) for _ in range(REGS)]
            row = b.zext(b.load(b.gep(r, [b.add(start, i)])), i64)
            x = b.add(base, b.mul(row, width))
            new = [op(old[j], row_part(x, j, narrow_row)) for j in range(REGS)]
            if AHEAD:
                # The same row's part for a later block. Rows sit in outer caches or memory.
                size = 1 if narrow_row else 2
                base8 = b.gep(b.bitcast(w, i8.as_pointer()), [b.mul(x, i64(size))])
                for k in range(0, TILE * size, 64):
                    fetch(b.gep(base8, [i64(AHEAD * TILE * size + k)]))
            k = b.add(i, i64(1))
            i.add_incoming(i64(0), before)
            i.add_incoming(k, loop)
            for j in range(REGS):
                old[j].add_incoming(v[j], before)
                old[j].add_incoming(new[j], loop)
            b.cbranch(b.icmp_signed("<", k, count), loop, after)
            b.position_at_end(after)
            result = [b.phi(words) for _ in range(REGS)]
            for j in range(REGS):
                result[j].add_incoming(v[j], before)
                result[j].add_incoming(new[j], loop)
            return result

        v = [b.load(ptr(s, b.add(at, i64(LANES * j))), align=2) for j in range(REGS)]
        v = apply(v, b.sub, i64(0), nsub, origin, stride, small)
        v = apply(v, b.add, nsub, nadd, origin, stride, small)
        v = apply(v, b.sub, i64(64), ssub, extra, i64(SUB), True)
        v = apply(v, b.add, b.add(i64(64), ssub), sadd, extra, i64(SUB), True)
        for j in range(REGS):
            b.store(v[j], ptr(d, b.add(at, i64(LANES * j))), align=2)
        return context.get_dummy_value()

    return sig, emit


# All channels fit in the 32 registers of AVX-512, so each placement row is read once from end to end.
WHOLE = LANES == 32 and H == 32 * LANES and SUB == H // 2 and bool(GATE) and not BYTE


@intrinsic
def _node(ctx, dst, src, table, rows, nsub, nadd, ssub, sadd):
    """dst = src - rows[0:nsub] + rows[nsub:nsub+nadd] in one pass over 32 registers, then the
    byte rows listed from rows[64] on the second half, whose registers alone stay in use."""
    n = types.int64

    def emit(context, b, signature, arguments):
        i8, i16, i64 = ir.IntType(8), ir.IntType(16), ir.IntType(64)
        words, bytes_ = ir.VectorType(i16, LANES), ir.VectorType(i8, LANES)
        d, s, w, r = [
            context.make_array(t)(context, b, value=v).data
            for t, v in zip(signature.args[:4], arguments[:4])
        ]
        nsub, nadd, ssub, sadd = arguments[4:]
        ptr = lambda base, k: b.bitcast(b.gep(base, [k]), words.as_pointer())
        w8 = b.bitcast(w, i8.as_pointer())

        def placement(row, j):
            return b.load(ptr(w, b.add(b.mul(row, i64(H)), i64(LANES * j))), align=2)

        def state(row, j):
            k = b.add(b.mul(row, i64(SUB)), i64(STATE_BYTE + LANES * j))
            return b.sext(b.load(b.bitcast(b.gep(w8, [k]), bytes_.as_pointer()), align=1), words)

        def apply(v, op, start, count, part):
            """v = op(v, row) for rows[start : start + count]."""
            before = b.block
            loop = b.append_basic_block("rows")
            after = b.append_basic_block("after")
            b.cbranch(b.icmp_signed(">", count, i64(0)), loop, after)
            b.position_at_end(loop)
            i = b.phi(i64)
            old = [b.phi(words) for _ in v]
            row = b.zext(b.load(b.gep(r, [b.add(start, i)])), i64)
            new = [op(x, part(row, j)) for j, x in enumerate(old)]
            k = b.add(i, i64(1))
            i.add_incoming(i64(0), before)
            i.add_incoming(k, loop)
            for x, a, c in zip(old, v, new):
                x.add_incoming(a, before)
                x.add_incoming(c, loop)
            b.cbranch(b.icmp_signed("<", k, count), loop, after)
            b.position_at_end(after)
            result = [b.phi(words) for _ in v]
            for x, a, c in zip(result, v, new):
                x.add_incoming(a, before)
                x.add_incoming(c, loop)
            return result

        v = [b.load(ptr(s, i64(LANES * j)), align=2) for j in range(32)]
        v = apply(v, b.sub, i64(0), nsub, placement)
        v = apply(v, b.add, nsub, nadd, placement)
        for j in range(16):
            b.store(v[j], ptr(d, i64(LANES * j)), align=2)
        v = apply(v[16:], b.sub, i64(64), ssub, state)
        v = apply(v, b.add, b.add(i64(64), ssub), sadd, state)
        for j in range(16):
            b.store(v[j], ptr(d, i64(LANES * (16 + j))), align=2)
        return context.get_dummy_value()

    return types.void(dst, src, table, rows, n, n, n, n), emit


@njit(cache=False, inline="always")
def tiles(dst, src, table, rows, nsub, nadd, ssub, sadd):
    """Placement rows start at rows[0], state rows at rows[64]. A block is loaded and stored once."""
    if WHOLE:
        _node(dst, src, table, rows, nsub, nadd, ssub, sadd)
        return
    half = SUB if GATE else SUB // 2  # state channels in each factor that has them
    for t in range(0, H, TILE):
        k = t % (H // 2)
        if k < half and (t >= H // 2 or not GATE):
            if t >= H // 2 and not GATE:
                k += half
            if BYTE:
                _block(dst, src, t, table, t, H, rows, nsub, nadd, 1, STATE_BYTE + k, ssub, sadd)
            else:
                _block(dst, src, t, table, t, H, rows, nsub, nadd, 0, STATE_BYTE + k, ssub, sadd)
        elif BYTE:
            _block(dst, src, t, table, t, H, rows, nsub, nadd, 1, 0, 0, 0)
        else:
            _block(dst, src, t, table, t, H, rows, nsub, nadd, 0, 0, 0, 0)


@intrinsic
def _one_side(ctx, out, at, pairs, start, shift, origin):
    """out[at : at + 16] = origin + the half of pairs[start : start + 16] chosen by shift."""
    if out != types.int32[::1] or pairs != types.int32[::1]:
        raise TypeError("expected int32[::1]")
    n = types.int64

    def emit(context, b, signature, args):
        i32 = ir.IntType(32)
        vec = ir.VectorType(i32, 16)
        data = lambda k: (
            context.make_array(signature.args[k])(context, b, value=args[k]).data
        )

        def splat(x):
            one = b.insert_element(
                ir.Constant(vec, ir.Undefined), b.trunc(x, i32), i32(0)
            )
            return b.shuffle_vector(
                one, ir.Constant(vec, ir.Undefined), ir.Constant(vec, [0] * 16)
            )

        q = b.bitcast(b.gep(data(2), [args[3]]), vec.as_pointer())
        v = b.lshr(b.load(q, align=4), splat(args[4]))
        v = b.add(b.and_(v, ir.Constant(vec, [32767] * 16)), splat(args[5]))
        b.store(v, b.bitcast(b.gep(data(0), [args[1]]), vec.as_pointer()), align=4)
        return context.get_dummy_value()

    return types.void(out, n, pairs, n, n, n), emit


@fixed((int32[:, :, ::1], int64, int64, int64, int64, int16[:, ::1]))
def advance(acc, old, new, side, counts, w1):
    h = w1.shape[1]
    L = acc[new, 0]
    shift = 15 * side
    off = acc[new, side, h + 1] * 768
    n0 = counts & 255
    n1 = (counts >> 8) & 255
    n2 = (counts >> 16) & 255
    n3 = (counts >> 24) & 255
    # Removals first. State rows do not depend on the king region.
    M = acc[new, 1, ACC_LIST : ACC_LIST + 256]
    # Whole groups of 16: what a list writes past its end is overwritten by the next one or unused.
    for i in range(0, n0, 16):
        _one_side(M, i, L, ACC_LIST + i, shift, off)
    for i in range(0, n1, 16):
        _one_side(M, n0 + i, L, ACC_LIST + 64 + i, shift, off)
    for i in range(0, n2, 16):
        _one_side(M, 64 + i, L, ACC_LIST + 128 + i, shift, 0)
    for i in range(0, n3, 16):
        _one_side(M, 64 + n2 + i, L, ACC_LIST + 192 + i, shift, 0)
    tiles(
        acc[new, side].view(np.int16),
        acc[old, side].view(np.int16),
        w1,
        M,
        n0,
        n1,
        n2,
        n3,
    )
    acc[new, side, h] = 1


@fixed((int32[:, :, ::1], int64, int64, int16[:, ::1]))
def rebuild_side(acc, ply, side, w1):
    h = w1.shape[1]
    w = sets(acc, ply)
    off = acc[ply, side, h + 1] * 768
    shift = 15 * side
    M = acc[ply, 1, ACC_LIST : ACC_LIST + 256]
    n = 0
    k = 0
    o = w[0] | w[1]
    while o:
        sq = lowest_set_bit(o)
        x = U(1) << U(sq)
        o &= o - U(1)
        p = piece_of(w, x)
        e = (PAIR[p, sq] >> shift) & 32767
        M[n] = off + e
        n += 1
        t = state_of(w, x, int(p > 6))
        if t:
            M[64 + k] = (t - 1) * 768 + e
            k += 1
    tiles(acc[ply, side].view(np.int16), w1[w1.shape[0] - 1], w1, M, 0, n, 0, k)
    acc[ply, side, h] = 1


@fixed((int8[::1], int32[:, :, ::1], int64, int16[:, ::1], int16[::1]))
def nn_refresh(bd, acc, ply, w1, b1):
    h = w1.shape[1]
    nb = 8
    mg = 0
    eg = 0
    phase = 0
    count = 0
    wmeta = 0
    bmeta = 0
    w = sets(acc, ply)
    for k in range(WORDS):
        w[k] = U(0)
    for sq in range(64):
        p = bd[SQ120[sq]]
        if p:
            x = U(1) << U(sq)
            w[0 if p <= 6 else 1] |= x
            mg += MG[(p - 1) * 64 + sq]
            eg += EG[(p - 1) * 64 + sq]
            phase += PHASE[p - 1]
            count += 1
            typ = PIECE_TYPE[p]
            w[1 + typ] |= x
            if typ != 6:
                unit = (
                    PIECE_VAL[p]
                    + META_COUNT_UNIT
                    + (META_MAJOR_UNIT if typ == 4 or typ == 5 else 0)
                )
                if p <= 6:
                    wmeta += unit
                else:
                    bmeta += unit
            if p == 6:
                acc[ply, 0, h + 1] = region(sq, nb)
            elif p == 12:
                acc[ply, 1, h + 1] = region(sq ^ 56, nb)
    fill_sets(w)
    acc[ply, 0, h + 12] = mg
    acc[ply, 0, h + 13] = eg
    acc[ply, 0, h + 14] = phase
    acc[ply, 0, h + 15] = count
    acc[ply, 1, h + 12] = wmeta
    acc[ply, 1, h + 13] = bmeta
    for side in range(2):
        acc[ply, side, h + 2] = 0
        acc[ply, side, h + 3] = 0
        rebuild_side(acc, ply, side, w1)


UNIT = np.zeros(13, np.int32)
for _p in range(1, 13):
    _t = PIECE_TYPE[_p]
    if _t != 6:
        UNIT[_p] = (
            PIECE_VAL[_p]
            + META_COUNT_UNIT
            + (META_MAJOR_UNIT if _t == 4 or _t == 5 else 0)
        )


@fixed((int32[::1], int64, int64, int32, int32[:, :, ::1], int64, int16[:, ::1], int64))
def nn_commit(st, p, cap, m, acc, ply, w1, post):
    """Material, phase and king region of the child. Rows are found later from its bitboards."""
    h = w1.shape[1]
    child = ply + 1
    fr = m & M_FROM
    to = (m & M_TO) >> 7
    promo = (m & M_PROMO) >> 14
    landing = promo + (6 if p > 6 else 0) if promo else p
    src = (p - 1) * 64 + SQ64[fr]
    dst = (landing - 1) * 64 + SQ64[to]
    target = to
    if m & F_EP:
        target = to - 10 if p == 1 else to + 10
    a = acc[ply, 0, h + 1]
    b = acc[ply, 1, h + 1]
    if p == 6:
        a = region(SQ64[to], 8)
    elif p == 12:
        b = region(SQ64[to] ^ 56, 8)
    acc[child, 0, h] = 0
    acc[child, 1, h] = 0
    if post:
        # st is the child. A sibling's descendants may need this node later.
        w = sets(acc, child)
        bb = st.view(np.uint64)
        for k in range(8):
            w[k] = bb[COLOUR + k]
    acc[child, 0, h + 1] = a
    acc[child, 1, h + 1] = b
    acc[child, 0, h + 2] = int(a != acc[ply, 0, h + 1])
    acc[child, 1, h + 2] = int(b != acc[ply, 1, h + 1])
    mg = acc[ply, 0, h + 12] + MG[dst] - MG[src]
    eg = acc[ply, 0, h + 13] + EG[dst] - EG[src]
    phase = acc[ply, 0, h + 14]
    count = acc[ply, 0, h + 15]
    white = acc[ply, 1, h + 12]
    black = acc[ply, 1, h + 13]
    if promo:
        phase += PHASE[landing - 1] - PHASE[p - 1]
        if p <= 6:
            white += UNIT[landing] - UNIT[p]
        else:
            black += UNIT[landing] - UNIT[p]
    if cap:
        victim = (cap - 1) * 64 + SQ64[target]
        mg -= MG[victim]
        eg -= EG[victim]
        phase -= PHASE[cap - 1]
        count -= 1
        if cap <= 6:
            white -= UNIT[cap]
        else:
            black -= UNIT[cap]
    elif m & F_CASTLE:
        rf = fr + 3 if to > fr else fr - 4
        rt = fr + 1 if to > fr else fr - 1
        r0 = (p - 3) * 64 + SQ64[rf]
        r1 = (p - 3) * 64 + SQ64[rt]
        mg += MG[r1] - MG[r0]
        eg += EG[r1] - EG[r0]
    acc[child, 0, h + 12] = mg
    acc[child, 0, h + 13] = eg
    acc[child, 0, h + 14] = phase
    acc[child, 0, h + 15] = count
    acc[child, 1, h + 12] = white
    acc[child, 1, h + 13] = black


@fixed((int8[::1], int32[::1], int32, int32[:, :, ::1], int64, int16[:, ::1]))
def nn_push(bd, st, m, acc, ply, w1):
    p = bd[m & M_FROM]
    target = (m & M_TO) >> 7
    if m & F_EP:
        target = target - 10 if p == 1 else target + 10
    nn_commit(st, p, bd[target], m, acc, ply, w1, 0)


@fixed((int32[:, :, ::1], int64, int16[:, ::1]))
def update(acc, node, w1):
    """Compute both perspectives of a node whose eight occupancy words are set."""
    h = w1.shape[1]
    w = sets(acc, node)
    fill_sets(w)
    last = -1
    counts = 0
    for side in range(2):
        if acc[node, side, h]:
            continue
        old = node
        fresh = False
        while old > 0 and not acc[old, side, h]:
            if acc[old, side, h + 2]:
                fresh = True
            old -= 1
        if not fresh and acc[old, side, h]:
            if old != last:
                counts = compare(acc, old, node)
                last = old
            if counts >= 0:
                advance(acc, old, node, side, counts, w1)
                continue
        # The king changed region. Start from the last board seen with the king there.
        slot = CACHE + 8 * side + acc[node, side, h + 1]
        counts = compare(acc, slot, node) if acc[slot, side, h] else -1
        last = -1
        if counts >= 0:
            advance(acc, slot, node, side, counts, w1)
        else:
            rebuild_side(acc, node, side, w1)
        a = acc[slot, side].view(np.uint64)
        b = acc[node, side].view(np.uint64)
        for k in range(h // 4):
            a[k] = b[k]
        a = sets(acc, slot)
        for k in range(WORDS):
            a[k] = w[k]
        acc[slot, side, h] = 1


@njit(cache=False, inline="always")
def ensure(st, acc, ply, w1):
    """Bring both perspectives of the current board (st) up to date."""
    h = w1.shape[1]
    if acc[ply, 0, h] and acc[ply, 1, h]:
        return
    if ply > 1 and not (acc[ply - 1, 0, h] and acc[ply - 1, 1, h]):
        update(acc, ply - 1, w1)
    w = sets(acc, ply)
    bb = st.view(np.uint64)
    for k in range(8):
        w[k] = bb[COLOUR + k]
    update(acc, ply, w1)


@njit(cache=False, inline="always")
def mop_up_term(bd, st, acc, ply, h, count):
    """Small geometric bonus in trivially won bare-king endings.

    Material summaries are maintained incrementally in unused accumulator
    metadata slots, so this hot-path check does not scan the board. The
    board is only read for bishop+knight, to find the bishop's colour.
    """
    if not MOPUP_ENABLED or count > MOPUP_MAX_PIECES:
        return 0
    wmeta = int(acc[ply, 1, h + 12])
    bmeta = int(acc[ply, 1, h + 13])
    wmat = wmeta & 0xFFFF
    bmat = bmeta & 0xFFFF
    wnon = (wmeta >> 16) & 0xF
    bnon = (bmeta >> 16) & 0xF
    wmajor = (wmeta >> 20) & 0xF
    bmajor = (bmeta >> 20) & 0xF
    winner = -1
    kbn = False
    if bnon == 0 and (
        (wmat >= MOPUP_MIN_MATERIAL and wmajor > 0) or (wnon == 2 and wmat == 660)
    ):
        winner = WHITE
    elif wnon == 0 and (
        (bmat >= MOPUP_MIN_MATERIAL and bmajor > 0) or (bnon == 2 and bmat == 660)
    ):
        winner = BLACK
    elif bnon == 0 and wnon == 2 and wmat == 650:
        winner = WHITE
        kbn = True
    elif wnon == 0 and bnon == 2 and bmat == 650:
        winner = BLACK
        kbn = True
    else:
        return 0
    if winner == WHITE:
        wksq = SQ64[st[ST_KSQ_W]]
        lksq = SQ64[st[ST_KSQ_B]]
    else:
        wksq = SQ64[st[ST_KSQ_B]]
        lksq = SQ64[st[ST_KSQ_W]]
    bonus = int(MOPUP_GEOM[wksq, lksq])
    if kbn:
        # Bishop and knight: mate only happens in a corner of the bishop's colour,
        # so reward distance to the nearer such corner (a1/h8 dark, a8/h1 light).
        bpiece = 3 if winner == WHITE else 9
        bc = 0
        for i in range(64):
            if bd[SQ120[i]] == bpiece:
                bc = ((i >> 3) + (i & 7)) & 1
                break
        lf = lksq & 7
        lr = lksq >> 3
        if bc == 0:
            d = min(max(lf, lr), max(7 - lf, 7 - lr))
        else:
            d = min(max(lf, 7 - lr), max(7 - lf, lr))
        bonus += 24 * (7 - d)
    return bonus if st[ST_SIDE] == winner else -bonus


@fixed((int8[::1], int32[::1], int32[:, :, ::1], int64, int16[:, ::1], int16[::1]))
def evaluate_net(bd, st, acc, ply, w1, w2):
    h = w1.shape[1]
    ensure(st, acc, ply, w1)
    count = acc[ply, 0, h + 15]
    phase = min(24, acc[ply, 0, h + 14])
    base = (acc[ply, 0, h + 12] * phase + acc[ply, 0, h + 13] * (24 - phase)) // 24
    side = st[ST_SIDE]
    if side:
        base = -base
    # Neural channels occupy the first h int16 cells of each int32 row.
    # The original metadata at int32 indices h through h+15 is untouched.
    total = np.int64(0)
    if h == H:
        bucket = max(0, (count - 5) * 4 // 7) if N == 16 else (count - 2) // 4
        row = w2[bucket * STRIDE : (bucket + 1) * STRIDE]
        us = acc[ply, side, : H // 2].view(np.int16)
        them = acc[ply, side ^ 1, : H // 2].view(np.int16)
        total = output(us, them, row)
    result = base + (total * CP_SCALE) // (QA * QA * QB)
    # Scale with material left on the board (trade when ahead, keep pieces when behind) and
    # fade toward zero as the fifty-move counter grows so a winning side keeps making progress.
    wmat = int(acc[ply, 1, h + 12]) & 0xFFFF
    bmat = int(acc[ply, 1, h + 13]) & 0xFFFF
    result = result * (208 + (wmat + bmat) // 120) // 256
    result -= result * int(st[ST_HALF]) // 212
    if MOPUP_ENABLED and count <= MOPUP_MAX_PIECES:
        result += mop_up_term(bd, st, acc, ply, h, count)
    return min(20000, max(-20000, result))


def dummy_nn():
    return (
        np.zeros((769, 256), np.int16),
        np.zeros(256, np.int16),
        np.zeros(8 * 513, np.int16),
        np.int32(0),
    )


@njit(cache=False, nogil=True, error_model="numpy")
def evaluate(bd, st, mode, tbl_mg, tbl_eg, acc, ply, w1, w2, b2):
    return evaluate_net(bd, st, acc, ply, w1, w2)

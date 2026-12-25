"""T13 quiet ordering inputs. Mailbox geometry and histories only, no making moves."""
import numpy as np
from numba import njit

# P,N,B,R,Q,K, with both pawn directions. Offboard mailbox cells are sentinels.
_DIR = np.array([
    [9, 11, 0, 0, 0, 0, 0, 0],
    [8, 12, 19, 21, -8, -12, -19, -21],
    [9, -9, 11, -11, 0, 0, 0, 0],
    [1, -1, 10, -10, 0, 0, 0, 0],
    [1, -1, 10, -10, 9, -9, 11, -11],
    [1, -1, 10, -10, 9, -9, 11, -11],
    [-9, -11, 0, 0, 0, 0, 0, 0],
], np.int64)
_LEN = np.array([2, 8, 4, 4, 8, 8, 2], np.int64)
_KIND = np.array([0, 1, 2, 2, 3, 4, 5, 1, 2, 2, 3, 4, 5], np.int64)
# Signed history bins. Lookup values combine a linear core with a coarser tail.
_EDGES = (30, 95, 225, 450, 825, 1400, 2200, 3300, 4700, 6400, 8500, 11100, 14800, 20500)
_bins = np.arange(0, 49153)
_BIN = np.asarray(np.searchsorted(_EDGES, _bins, side="left") + (_bins > 0), np.int8)
_FOLD = np.asarray([0, 0, 1, 2, 3, 3, 2, 1, 0, 0], np.int64)
# Describe every range. The offsets below must agree with the offline bounds check.
WIDTHS = (4, 31, 31, 31, 31, 124, 192, 192, 8, 36, 36, 36, 42, 42, 3, 28, 8, 36, 12, 28)
SIZE = sum(WIDTHS)


@njit(cache=True, nogil=True)
def attacks(bd, a):
    # Packed attack count and least attacker class for each colour on 120 squares.
    for i in range(240):
        a[i] = 7
    for org in range(21, 99):
        p = int(bd[org])
        if p <= 0:
            continue
        base = 120 if p > 6 else 0
        k = p - (7 if p > 6 else 1)
        if p == 7:
            k = 6
        sc = _KIND[p]
        slide = 2 <= k <= 4
        for j in range(_LEN[k]):
            step = _DIR[k,j]
            z = org + step
            while bd[z] >= 0:
                v = a[base+z]
                a[base+z] = (v & -8) + 8 + min(sc, v & 7)
                if bd[z] or not slide:
                    break
                z += step


@njit(inline='always')
def risk(attack, protected, unit):
    if attack < 8:
        return 0 if protected else 1
    v = attack & 7
    if not protected:
        return 5
    return 2 if v > unit else 3 if v == unit else 4


@njit(inline='always')
def binned(v):
    if v < 0:
        return 15 - _BIN[min(49152, -v)]
    return 15 + _BIN[min(49152, v)]


@njit(cache=True, nogil=True)
def pressure(bd, a, side, k, unit, fr, to):
    """Highest direct threat made and most vulnerable teammate covered from destination."""
    d = 6 if side and k == 0 else k
    slide = 2 <= k <= 4
    enemy = (1-side)*120
    top = 0
    saves = 0
    for j in range(_LEN[d]):
        step = _DIR[d,j]
        z = to + step
        if slide:
            while bd[z] == 0 or z == fr:
                z += step
        p = bd[z]
        if p <= 0 or z == fr:
            continue
        v = _KIND[p]
        if (p > 6) == (side != 0):
            if a[enemy+z] >= 8 and v < 5:
                saves = max(saves, 2 if a[side*120+z] < 8 else 1)
        else:
            if v == 5:
                value = 6
            elif a[enemy+z] < 8:
                value = 5 if v > 1 else 4
            else:
                value = 3 if v > unit else (2 if v == unit else 1)
            top = max(top, value)
    return top, saves


@njit(cache=True, nogil=True)
def keys(bd, a, side, enemy_king, pieces, prev2, move, old, h, c1, c2):
    fr = move & 127
    to = (move >> 7) & 127
    p = bd[fr]
    k = p - 1 - 6*side
    unit = _KIND[p]
    special = 1 if old == 90000000 else 2 if old == 89000000 else 3 if old == 88000000 else 0
    tot = binned(h+c1+c2)
    ff, tf = fr % 10, to % 10
    sr, tr = fr // 10 - 2, to // 10 - 2
    r0 = 7-sr if side else sr
    r1 = 7-tr if side else tr
    origin = k*32 + r0*4 + _FOLD[ff]
    target = k*32 + r1*4 + _FOLD[tf]
    own = side*120
    opp = 120-own
    src = risk(a[opp+fr], a[own+fr] >= 8, unit)
    # A non-pawn, non-castling mover itself attacks the target on the parent board.
    castle = (move & (1 << 19)) != 0
    other = a[own+to] >= (8 if k == 0 or castle else 16)
    dst = risk(a[opp+to], other, unit)
    threat, covers = pressure(bd, a, side, k, unit, fr, to)
    king_distance = max(abs(tf - enemy_king % 10), abs(to // 10 - enemy_king // 10))
    direction = 3 if castle else (2 if r1 > r0 else 1 if r1 == r0 else 0)
    late = 1 if pieces <= 12 else 0
    return (special, 4+binned(h), 35+binned(c1), 66+binned(c2), 97+tot,
            128+special*31+tot, 252+origin, 444+target, 636+late*4+direction,
            644+k*6+src, 680+k*6+dst, 716+src*6+dst,
            752+k*7+threat, 794+dst*7+threat, 836+covers,
            839+special*7+threat, 867+king_distance, 875+k*6+min(king_distance,5),
            911+k*2+int(prev2 == p*120+fr), 923+late*14+int(src >= 4)*7+threat)

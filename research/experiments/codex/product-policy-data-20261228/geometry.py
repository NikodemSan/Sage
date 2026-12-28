"""Sage move policy. Board geometry shared by label preparation and the player."""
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


# Orient the board as if the player on move were White. HIGH set for
# an attacked occupant if the attacker is cheaper or the piece is undefended.
HIGH = 768
PAD = 1536
NC = 6*6*6*7*3


@njit(inline='always')
def feature(bd, a, side, sq, org):
    p = bd[org]
    k = p-1
    pc = (k+6) % 12 if side else k
    opp = 120 if p <= 6 else 0
    bad = risk(a[opp+org],a[120-opp+org]>=8,_KIND[p]) >= 4
    return (sq ^ (side*56)) + pc*64 + (HIGH if bad else 0)


@njit(cache=True, nogil=True)
def category(bd, a, side, fr, to, castle):
    p = bd[fr]
    k = p - 1 - side*6
    unit = _KIND[p]
    own = side*120
    opp = 120-own
    src = risk(a[opp+fr], a[own+fr]>=8, unit)
    other = a[own+to] >= (8 if k==0 or castle else 16)
    dst = risk(a[opp+to], other, unit)
    threat, covers = pressure(bd, a, side, k, unit, fr, to)
    return ((((k*6+src)*6+dst)*7+threat)*3+covers)

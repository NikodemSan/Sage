"""A small ranking model for ordinary quiet moves in the Sage mailbox."""
import numpy as np
from numba import njit

# One bit per piece that could attack by displacement on an empty board.
# Alignment is only a hint. Do not test intervening squares or make a move.
def _lead_tables():
    mask = np.zeros((120, 120), np.int16)
    square = np.zeros((2, 120), np.int16)
    for a in range(64):
        x = 21 + a % 8 + (a // 8) * 10
        for side in (0, 1):
            rank = (a // 8) ^ (7 * side)
            square[side, x] = 4*rank + min(a % 8, 7 - a % 8)
        for b in range(64):
            if b == a:
                continue
            y = 21 + b % 8 + (b // 8) * 10
            f = abs(a % 8 - b % 8)
            dy = b // 8 - a // 8
            r = abs(dy)
            m = ((f*r == 2) << 2) | ((f == r) << 3) | ((f*r == 0) << 4)
            m |= ((f*r == 0 or f == r) << 5) | ((max(f, r) == 1) << 6)
            mask[x, y] = m | (m << 6) | ((f == 1 and dy == 1) << 1) | ((f == 1 and dy == -1) << 7)
    return mask, square


_LEAD_RAY, _LEAD_SQ = _lead_tables()
_LEAD_EDGES = (30, 95, 225, 450, 825, 1400, 2200, 3300, 4700, 6400, 8500, 11100, 14800, 20500)
_LEAD_VALUES = np.arange(49153)
_LEAD_BUCKET = (np.searchsorted(_LEAD_EDGES, _LEAD_VALUES) + (_LEAD_VALUES > 0)).astype(np.int8)
WIDTHS = (31, 186, 192, 192, 48, 96, 16)
SIZE = sum(WIDTHS)


@njit(cache=False, inline='always')
def lead_keys(bd, side, king, last, earlier, move, raw):
    fr = move & 127
    to = (move >> 7) & 127
    p = bd[fr]
    k = p - side*6 - 1
    u = max(last, 0)
    rival = u // 120
    sq = u % 120
    pawn = 7 - 6*side
    step = 10 - 20*side
    old = 15 + (_LEAD_BUCKET[raw] if raw >= 0 else -_LEAD_BUCKET[-raw])
    origin = (int(bd[fr+step-1] == pawn or bd[fr+step+1] == pawn)
              + 2*((_LEAD_RAY[sq, fr] >> rival) & 1) + 4*int(earlier == p*120+fr))
    dest = (int(bd[to+step-1] == pawn or bd[to+step+1] == pawn)
            + 2*((_LEAD_RAY[sq, to] >> rival) & 1) + 4*((_LEAD_RAY[to, sq] >> p) & 1)
            + 8*((_LEAD_RAY[to, king] >> p) & 1))
    return (old, 31 + k*31 + old,
            217 + k*32 + _LEAD_SQ[side, fr], 409 + k*32 + _LEAD_SQ[side, to],
            601 + k*8 + origin, 649 + k*16 + dest, 745 + (origin & 3)*4 + (dest & 3))

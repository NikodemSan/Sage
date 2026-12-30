"""Build the hybrid board and the exchange and generation variants from T13."""
import importlib.util

TABLES = '''# Six type bitboards share a word array with the two colour bitboards.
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


'''
CHECK = '''@fixed((int32[::1], int64, int64, uint64, uint64))
def threatened(st, sq, by, enemy, occupied):
    # The colour mask may already exclude the victim of a proposed move.
    # Only enemy type bits can be read, so no board edits are needed.
    bb = st.view(np.uint64)
    s = SQ64[sq]
    direct = (PAWNS[by, s] & bb[TYPE + WP]) | (JUMPS[s] & bb[TYPE + WN]) | (STEPS[s] & bb[TYPE + WK])
    if direct & enemy:
        return True
    queens = bb[TYPE + WQ]
    line = enemy & ((DIAG[s] & (queens | bb[TYPE + WB])) | (ORTH[s] & (queens | bb[TYPE + WR])))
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


'''
MAKE = '''    bb = st.view(np.uint64)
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

'''
SEE = '''@fixed((int32[::1], int64, int64, uint64))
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
    line = us & ((DIAG[s] & (queen | bb[TYPE + WB])) | (ORTH[s] & (queen | bb[TYPE + WR])))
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


'''
LEAP = '''            s = SQ64[sq]
            moves = (JUMPS[s] if pt == 2 else STEPS[s]) & targets
            # Mailbox offset order matches increasing square number.
            while moves:
                t = SQ120[lowest_set_bit(moves)]
                mv[n] = sq | (t << 7) | (F_CAPTURE if enemy & BIT[t] else 0)
                n += 1
                moves &= moves - np.uint64(1)
'''
RAYS = '''            if captures_only:
                # Most sliders have at most one opposing piece on their
                # lines. Fall through for multiple targets to keep ray order.
                s = SQ64[sq]
                hits = enemy & (DIAG[s] if pt == 3 else (ORTH[s] if pt == 4 else DIAG[s] | ORTH[s]))
                if not hits:
                    continue
                if not (hits & (hits - np.uint64(1))):
                    j = lowest_set_bit(hits)
                    if not (BETWEEN[s, j] & occupied):
                        mv[n] = sq | (SQ120[j] << 7) | F_CAPTURE
                        n += 1
                    continue
'''


def replace(s, a, b, count=1):
    assert s.count(a) == count, (a, s.count(a))
    return s.replace(a, b)


def span(s, a, b, middle):
    i = s.index(a)
    j = s.index(b, i + len(a))
    return s[:i] + middle + s[j:]


def board(s, generation):
    s = replace(s, 'int32[16]   scalar state, see ST_* below', 'int32[26]   scalar state and eight packed masks')
    s = replace(s, 'int32[MAX_PLY, 4]  captured piece, castle rights, ep square, halfmove counter',
                'int32[MAX_PLY + 2, 22]  captured piece, rights, ep, halfmove, pawn key and masks')
    s = replace(s, 'from numba import boolean,', 'from numba import uint64, boolean,')
    s = replace(s, 'ST_OCCUPANCY = 9  # Two consecutive 32-bit words per colour.',
                'ST_OCCUPANCY = 10  # Aligned start of eight uint64 words.')
    s = span(s, 'OCC_WORD = ', 'N_OFF = ', '''for _s in range(64):
    SQ64[SQ120[_s]] = _s

''')
    s = replace(s, '_rng = np.random', TABLES + '_rng = np.random')
    s = replace(s, 'np.zeros(16, dtype=np.int32)', 'np.zeros(26, dtype=np.int32)')
    s = replace(s, 'MAX_PLY + 2, 9)', 'MAX_PLY + 2, 22)')
    s = replace(s, 'st[ST_OCCUPANCY:ST_OCCUPANCY + 4] = 0',
                'st[ST_OCCUPANCY:] = 0\n    bb = st.view(np.uint64)')
    s = replace(s, 'st[ST_OCCUPANCY + 2 * int(p >= BP) + OCC_WORD[square]] |= OCC_BIT[square]',
                'bb[COLOUR + int(p >= BP)] |= BIT[square]\n                bb[TYPE + PIECE_TYPE[p]] |= BIT[square]')
    i = s.index('@intrinsic\ndef lowest_set_bit')
    j = s.index('@fixed(', i)
    ctz = s[i:j]
    s = s[:i] + s[j:]
    i = s.rindex('@fixed(', 0, s.index('def attacked('))
    j = s.rindex('@fixed(', 0, s.index('def in_check('))
    s = s[:i] + ctz + CHECK + s[j:]
    s = replace(s, 'for word in range(4):\n        st[ST_OCCUPANCY + word] = undo[ply, 5 + word]',
                'for word in range(16):\n        st[ST_OCCUPANCY + word] = undo[ply, 6 + word]')
    s = span(s, '    undo[ply, 0] = cap\n', '    h ^= Z_CASTLE[st[ST_CASTLE]]', MAKE)
    s = replace(s, 'st[theirs + OCC_WORD[csq]] ^= OCC_BIT[csq]', 'bb[TYPE + WP] ^= BIT[csq]')
    s = replace(s, 'st[theirs + OCC_WORD[to]] ^= OCC_BIT[to]', 'bb[TYPE + PIECE_TYPE[cap]] ^= BIT[to]')
    s = replace(s, 'st[ours + OCC_WORD[to]] ^= CASTLE_OCC_XOR[to]', 'bb[TYPE + WR] ^= CASTLE_ROOK[to]')
    s = span(s, '    if attacked(bd, ksq, side ^ 1):\n        unmake_move', '    return True\n', '')
    s = replace(s, '    ksq = st[ST_KSQ_W] if side == WHITE else st[ST_KSQ_B]\n    return True', '    return True')
    s = replace(s, 'attacked(bd, ', 'attacked(st, ', 7)
    header = '''    bb = st.view(np.uint64)
    pieces = bb[COLOUR + side]
'''
    if generation:
        header += '''    enemy = bb[COLOUR + (side ^ 1)]
    occupied = pieces | enemy
    targets = enemy if captures_only else ~pieces
'''
        s = span(s, '            for i in range(8):\n                t = sq + (N_OFF', '            if pt == 6 and not captures_only', LEAP)
        s = replace(s, '            d0 = 0 if pt == 3', RAYS + '            d0 = 0 if pt == 3')
    s = span(s, '    base = ST_OCCUPANCY + 2 * side', '    while pieces != 0:', header)
    assert 'OCC_WORD' not in s and 'OCC_BIT' not in s
    return s


def search(s, exchanges):
    s = replace(s, '("st", np.int32, (16,))', '("st", np.int32, (26,))')
    s = replace(s, 'MAX_PLY + 2, 9)', 'MAX_PLY + 2, 22)')
    s = replace(s, 'attacked(bd,', 'attacked(st,', 5)
    if not exchanges:
        return s
    s = replace(s, 'from numba import int8,', 'from numba import uint64, int8,')
    s = replace(s, 'from zboard import (\n', '''from zboard import (
    BIT, COLOUR, TYPE, PAWNS, FIRST_PAWN, JUMPS, STEPS, DIAG, ORTH, BETWEEN, PRIORITY, WB, WR, WQ, lowest_set_bit,
''')
    i = s.rindex('@fixed(', 0, s.index('def least_attacker('))
    j = s.rindex('@fixed(', 0, s.index('def see_ge('))
    s = s[:i] + SEE + s[j:]
    s = replace(s, 'Pieces are lifted off the board while exchanging (so x-rays appear) and restored.',
                'Clear local occupancy bits for x-rays without changing the board.')
    s = span(s, '    n = 0\n    sbuf[0] = fr', '    stm = side\n', '''    bb = st.view(np.uint64)
    occupied = (bb[COLOUR] | bb[COLOUR + 1]) ^ BIT[fr]
    if m & F_EP:
        csq = to - 10 if side == WHITE else to + 10
        occupied ^= BIT[csq]
''')
    s = replace(s, 'least_attacker(bd, to, stm)', 'least_attacker(st, to, stm, occupied)')
    s = replace(s, 'least_attacker(bd, to, stm ^ 1)', 'least_attacker(st, to, stm ^ 1, occupied)')
    s = span(s, '        sbuf[2 * n] = s', '    return res == 1', '        occupied ^= BIT[s]\n')
    s = replace(s, '    sbuf = state["sbuf"][:]\n', '', 2)
    s = replace(s, '    ("sbuf", np.int32, (128,)),\n', '')
    s = s.replace(', sbuf)', ', st)')
    assert 'sbuf' not in s
    return s


def module(path):
    spec = importlib.util.spec_from_file_location(path.parent.name, path)
    obj = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(obj)
    return obj


def tune(tag, name, data, work, start):
    mode = tag.removeprefix('late-')
    if tag.startswith('late-'):
        data = module(work).tune(name, data, 'late')
    if mode != 'core':
        s = data.decode('utf-8').replace('\r\n', '\n')
        if name == 'zboard.py':
            s = board(s, mode == 'moves')
        elif name == 'zsearch.py':
            s = search(s, mode in ('exchange', 'moves'))
        elif name == 'zengine.py' and mode in ('exchange', 'moves'):
            s = replace(s, '        self.sbuf = self._storage["sbuf"]\n', '')
        if s != data.decode('utf-8').replace('\r\n', '\n'):
            data = s.encode('utf-8')
    if tag.startswith('late-') and name in ('zboard.py', 'zsearch.py', 'zeval.py'):
        data = module(start).tune(name, data, 'both')
    compile(data, name, 'exec')
    return data

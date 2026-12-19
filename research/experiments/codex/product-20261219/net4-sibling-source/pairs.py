"""Common-parent supervision from the frozen Lichess survey. No model access."""
import hashlib
import json
import os
import sys
from collections import Counter
from pathlib import Path

for env in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS'):
    os.environ[env] = '1'
import chess
import numpy as np
import zstandard as z

ROOT = Path(__file__).resolve().parent
BASE = ROOT.parent
LABEL = BASE / 'net4-sibling-labels'
sys.path.insert(0, str(LABEL))
from format import sorted_candidate, extract
from sample import decode, get, header, etag, url, size

if not __debug__:
    raise RuntimeError('Assertions in the pinned survey must be enabled')

class DataError(Exception):
    pass

def check(cond, message):
    if not cond:
        raise DataError(message)

def read(path):
    return json.loads(path.read_bytes())

def sha(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()

def digest(data):
    return hashlib.sha256(data).hexdigest()

def atomic(path, writer):
    """Adjacent temporary file, single writer per path under the pilot lock."""
    tmp = path.with_suffix(path.suffix + '.partial')
    with tmp.open('wb') as f:
        writer(f)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)

def save(path, rec):
    data = (json.dumps(rec, sort_keys=True, indent=2, allow_nan=False) + '\n').encode('ascii')
    atomic(path, lambda f: f.write(data))

def save_array(path, a):
    atomic(path, lambda f: np.save(f, a, allow_pickle=False))
    return dict(sha256=sha(path), rows=len(a), path=path.name)

# Exact same key as net4-scale812/{thin.cpp,audit.py}. No counters, EP or rights.
def mix(x):
    x = ((x ^ (x >> 30)) * 0xbf58476d1ce4e5b9) & 0xffffffffffffffff
    x = ((x ^ (x >> 27)) * 0x94d049bb133111eb) & 0xffffffffffffffff
    return x ^ (x >> 31)

COEFF = [mix(0x987654321 + pc) for pc in range(768)] + [0]
INIT = (mix(1234567), mix(1234568))

def codes(b):
    # Group by piece code, then ascending square. 768 padding is added afterwards.
    for c, side in enumerate((chess.WHITE, chess.BLACK)):
        for p in chess.PIECE_TYPES:
            base = (p - 1 + 6*c) << 6
            for sq in chess.scan_forward(b.pieces_mask(p, side)):
                yield base + sq

def key(pcs, stm):
    h = INIT[stm]
    for pc in pcs:
        h ^= COEFF[pc]
    return mix(h)

def fen_key(fen):
    b = chess.Board(fen)
    return key(codes(b), int(not b.turn))

def pack(b, cp):
    pcs = list(codes(b))
    wk, bk = b.king(True), b.king(False)
    stm = int(not b.turn)
    check(7 <= len(pcs) <= 32 and b.halfmove_clock in (0, 1), 'child fields')
    row = pcs + [768] * (32-len(pcs)) + [cp, b.halfmove_clock, wk | (bk << 8), stm]
    return row, key(pcs, stm)

def fast_pair(rec, e, count):
    """Match format.extract exactly through 'pair', adding the 7-man floor."""
    b = chess.Board(rec['fen'] + ' 0 1')
    if not b.is_valid() or b.is_check():
        return
    count['valid_quiet_root'] += 1
    if b.occupied.bit_count() < 7:
        count['small_root'] += 1
        return
    first, second = e['pvs'][:2]
    u, v = first['line'].split(None, 2), second['line'].split(None, 2)
    if len(u) < 2 or len(v) < 2:
        return
    # Test cheap rejection predicates before packing either board.
    moves = b.parse_uci(u[0]), b.parse_uci(v[0])
    for m in moves:
        if not m or m.promotion or b.is_capture(m):
            return
    if moves[0] == moves[1]:
        count['duplicate_child'] += 1
        return
    for m, line in zip(moves, (u, v)):
        b.push(m)
        if b.is_check():
            return
        # parse_uci handles standard-chess castling and king-to-rook UCI.
        reply = b.parse_uci(line[1])
        if not reply or reply.promotion or b.is_capture(reply):
            return
        b.pop()
    parent = key(codes(b), int(not b.turn))
    rows, keys = [], [parent]
    for m, pv in zip(moves, (first, second)):
        b.push(m)
        cp = pv['cp'] if b.turn else -pv['cp']
        check(type(cp) is int and abs(cp) <= 300, 'non-integer or out-of-range label')
        row, k = pack(b, cp)
        rows.append(row)
        keys.append(k)
        b.pop()
    check(len(set(keys)) == 3 and 10 <= rows[1][32]-rows[0][32] <= 180, 'order/identity')
    count['pair'] += 1
    count['child_' + ('black' if b.turn else 'white')] += 1
    if b.occupied.bit_count() >= 21:
        count['crowded'] += 1
    return rows, keys

def baseline(rec, e):
    """Independent packing from the original Python FEN-based survey."""
    try:
        p = extract(rec, e, Counter())
    except (ValueError, AssertionError):
        return
    if not p or chess.Board(rec['fen']).occupied.bit_count() < 7:
        return
    rows, keys = [], [fen_key(rec['fen'])]
    for fen, cp, m, reply in p:
        b = chess.Board(fen)
        pieces = sorted(64 * (q.piece_type - 1 + 6*int(not q.color)) + s
                        for s, q in b.piece_map().items())
        rows.append(pieces + [768]*(32-len(pieces))
                    + [cp, b.halfmove_clock, b.king(True)+256*b.king(False), int(not b.turn)])
        keys.append(fen_key(fen))
    return rows, keys

def candidates(plain, reference=False):
    """1-based interior index j is split(b'\\n')[j], as in make_probes.py."""
    count = Counter()
    rows, keys, lines = [], [], []
    for j, raw in enumerate(plain.split(b'\n')[1:-1], 1):
        rec = json.loads(raw)
        e = sorted_candidate(rec, count)
        if e is None:
            continue
        try:
            p = fast_pair(rec, e, count)
        except chess.InvalidMoveError:
            count['invalid_move'] += 1
            p = None
        except chess.IllegalMoveError:
            count['illegal_move'] += 1
            p = None
        except ValueError:
            # chess.Board rejects malformed FEN. Our own DataErrors propagate.
            count['invalid'] += 1
            p = None
        if reference:
            check(p == baseline(rec, e), f'pair mismatch at line {j}')
        if p:
            rows.append(p[0])
            keys.append(p[1])
            lines.append(j)
    check(len(lines) == count['pair'], 'candidate accounting')
    return (np.asarray(rows, '<i2').reshape(-1,2,36),
            np.asarray(keys, '<u8').reshape(-1,3),
            np.asarray(lines, '<u4'), dict(count))

def packed_keys(rows):
    """Cross-validate pieces and reconstruct all child keys, in bounded batches."""
    check(rows.dtype == np.dtype('<i2') and rows.shape[1:] == (36,), 'row dtype')
    pcs, sides = rows[:, :32], rows[:, 35]
    check((pcs >= 0).all() and (pcs <= 768).all(), 'invalid piece')
    check(((sides == 0) | (sides == 1)).all(), 'stm')
    h = np.bitwise_xor.reduce(np.asarray(COEFF, '<u8')[pcs], axis=1)
    h ^= np.asarray(INIT, '<u8')[sides]
    h = (h ^ (h >> 30)) * np.uint64(0xbf58476d1ce4e5b9)
    h = (h ^ (h >> 27)) * np.uint64(0x94d049bb133111eb)
    return h ^ (h >> 31)

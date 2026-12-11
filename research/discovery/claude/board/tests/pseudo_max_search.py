"""Hill-climb for positions with many pseudo-legal moves (mvbuf rows hold 256). White to move;
black king must not be attacked; white material obeys promotion limits (no white pawns)."""
import sys, os, random, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import numpy as np, zboard as zb
rng = random.Random(int(sys.argv[1]) if len(sys.argv) > 1 else 0)
SQ = zb.SQ120
def ok_material(pcs):
    c = {p: pcs.count(p) for p in (2,3,4,5)}
    extra = max(0,c[5]-1)+max(0,c[4]-2)+max(0,c[3]-2)+max(0,c[2]-2)
    return extra <= 8 and len(pcs) <= 15
def score(pos):
    bd = np.full(120, -1, np.int8)
    for s in range(64): bd[SQ[s]] = 0
    st = np.zeros(16, np.int32)
    for s, p in pos.items():
        bd[SQ[s]] = p
        if p == 6: st[zb.ST_KSQ_W] = SQ[s]
        if p == 12: st[zb.ST_KSQ_B] = SQ[s]
    if zb.attacked(bd, st[zb.ST_KSQ_B], 0): return -1
    mv = np.zeros(1024, np.int32)
    return zb.gen_moves(bd, st, mv, False)
best_overall = 0; t0 = time.time(); best_pos = None
while time.time() - t0 < float(sys.argv[2] if len(sys.argv) > 2 else 60):
    sqs = rng.sample(range(64), 18)
    pos = {sqs[0]: 6, sqs[1]: 12, sqs[2]: 7}
    pieces = [5]*9 + [4]*2 + [3]*2 + [2]*2
    for s, p in zip(sqs[3:], pieces): pos[s] = p
    cur = score(pos)
    for it in range(3000):
        new = dict(pos); k = rng.choice(list(new)); p = new.pop(k)
        if rng.random() < 0.2 and p not in (6, 12, 7):
            p = rng.choice([2,3,4,5])
        free = [s for s in range(64) if s not in new]
        new[rng.choice(free)] = p
        if not ok_material([v for v in new.values() if 2 <= v <= 5]): continue
        sc = score(new)
        if sc >= cur: pos, cur = new, sc
    if cur > best_overall: best_overall, best_pos = cur, pos
print("max pseudo-legal moves found:", best_overall)
b = ['.'] * 64
for s, p in best_pos.items(): b[s] = zb.PIECE_TO_CHAR[p]
rows = [''.join(b[r*8:(r+1)*8]) for r in range(7, -1, -1)]
import chess
fen = '/'.join(rows).replace('.', '1'); bb = chess.Board(fen + ' w - - 0 1'); print(bb.fen(), 'legal', bb.legal_moves.count(), 'valid', bb.is_valid())

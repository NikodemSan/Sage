"""Own double push next to a pinned enemy pawn: push_own_move stores the hash WITH the EP key
(pseudo-capture possible), whereas the same placement reached later has no EP key. python-chess
(and FIDE) treat them as the same position since exd3 is illegal -> engine undercounts repetitions.
Engine moves in the cycle are recorded with the exact calls get_move's normal path makes
(set_position + push_own_move); the decisive move is a real agent.get_move call."""
from history_common import *

START = '4k3/8/8/7q/4p3/8/3P4/K3R1N1 w - - 0 30'
W = ['d2d4', 'g1f3', 'f3g1', 'g1f3']          # engine (white) moves, recorded like the normal path
B = ['h5g6', 'g6h5', 'h5g6', 'g6h5']          # scripted opponent
E.new_game(); b = chess.Board(START)
for w, bl in zip(W, B):
    E.set_position(b.fen())
    m = next(int(E.mvbuf[0, i]) for i in range(zb.gen_moves(E.bd, E.st, E.mvbuf[0], False)) if zb.move_to_uci(int(E.mvbuf[0, i])) == w)
    E.push_own_move(m); b.push_uci(w); b.push_uci(bl)
_c=chess.Board(START); _c.push_uci('d2d4'); print('FEN after d2d4 (python-chess):', _c.fen())
print('decisive position:', b.fen())
saved = list(E.game_hashes)
SNAP.clear()
mv = get_move(b.fen(), 20000)
v = engine_rep_view(SNAP['last'], b)
print('engine move:', mv, 'score', E.last_info.get('score_cp'), 'depth', E.last_info.get('depth'))
print('f3g1 (eng_threefold, eng_revisit, pc_threefold, pc_2fold):', v['f3g1'])
c = chess.Board(START); c.push_uci('d2d4')
print('hash(after d2d4 via make_move) == hash(FEN after d2d4)?', E.game_hashes[1] == fen_hash(c.fen()),
      '| == hash after later f3g1 (same placement)?', E.game_hashes[1] == E.game_hashes[5])

print('--- control: same decisive call with game_hashes[1] replaced by the FEN-convention hash ---')
E.game_hashes = saved; E.game_hashes[1] = fen_hash(c.fen()); SNAP.clear()
mv = get_move(b.fen(), 20000); v = engine_rep_view(SNAP['last'], b)
print('engine move:', mv, 'score', E.last_info.get('score_cp'), '| f3g1:', v['f3g1'])

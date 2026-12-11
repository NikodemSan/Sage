"""(1) Engine as Black never sees the initial start position -> threefold through the start position is
undercounted. (2) Calling get_move twice with the same FEN (harness retry) duplicates history entries."""
from history_common import *

def rec(b, uci):
    E.set_position(b.fen())
    n = zb.gen_moves(E.bd, E.st, E.mvbuf[0], False)
    E.push_own_move(next(int(E.mvbuf[0, i]) for i in range(n) if zb.move_to_uci(int(E.mvbuf[0, i])) == uci))
    b.push_uci(uci)

E.new_game(); b = chess.Board()
for w, bl in [('g1f3', 'g8f6'), ('f3g1', 'f6g8'), ('g1f3', 'g8f6')]:
    b.push_uci(w); rec(b, bl)
b.push_uci('f3g1')
SNAP.clear(); mv = get_move(b.fen(), 3000)
v = engine_rep_view(SNAP['last'], b)
print('(1) black to move:', b.fen(), '| engine history entries:', len(SNAP['last']['gh']), 'true plies+1:', b.ply() + 1)
print('    f6g8 (eng_threefold, eng_revisit, pc_threefold, pc_2fold):', v['f6g8'], '| engine played', mv)

E.new_game(); b = chess.Board('r1bqkbnr/pppppppp/2n5/8/8/2N5/PPPPPPPP/R1BQKBNR w KQkq - 2 2')
get_move(b.fen(), 3000); get_move(b.fen(), 3000)
gh = E.game_hashes
print('(2) after two calls on the same FEN: len(game_hashes)=', len(gh), '; FEN hash occurs', gh.count(fen_hash(b.fen())), 'times')

"""Fallback path (time_left_ms<100) drops history -> engine misses a threefold it can claim while losing.
Run A: cycle moves played on the fallback path. Run B (control): identical moves but history recorded
exactly as the normal path would (set_position + push_own_move)."""
from history_common import *

START = '7k/8/8/3q2P1/5P2/8/5P2/K5N1 w - - 0 40'
BLACK_CYCLE = ['h8g8', 'g8h8']

def run(record):
    E.new_game(); SNAP.clear()
    b = chess.Board(START)
    for k in range(4):  # white moves at idx 0,2,4,6 on fallback path
        mv = get_move(b.fen(), 50)
        if record:
            E.set_position(b.fen()); E.push_own_move(next(m for m in E_legal() if zb.move_to_uci(m) == mv))
        b.push_uci(mv); b.push_uci(BLACK_CYCLE[k % 2])
    print('  position before decisive move (3rd occurrence on board):', b.fen(), 'claimable now:', b.can_claim_threefold_repetition())
    print('  game_hashes before decisive call:', len(E.game_hashes))
    mv = get_move(b.fen(), 20000)
    view = engine_rep_view(SNAP['last'], b)
    print('  engine move:', mv, 'score', E.last_info.get('score_cp'), 'depth', E.last_info.get('depth'))
    print('  engine/pychess view of g1h3 (eng_threefold, eng_revisit, pc_threefold, pc_2fold):', view['g1h3'])
    return mv

def E_legal():
    n = zb.gen_moves(E.bd, E.st, E.mvbuf[0], False); out = []
    for i in range(n):
        m = int(E.mvbuf[0, i])
        if zb.make_move(E.bd, E.st, E.undo, E.hs, m): zb.unmake_move(E.bd, E.st, E.undo, m); out.append(m)
    return out

print('Run A (fallback path, as agent.py does):'); a = run(False)
print('Run B (history recorded):'); bmv = run(True)

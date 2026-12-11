"""Game history leaks across games (agent.py never calls new_game between games).
Game 1: engine (losing) takes a threefold draw. Game 2 starts from the same FEN (halfmove 8, e.g. a
colour-repeat of an opening-suite position): engine now believes g1h3 is an immediate threefold draw
although python-chess says the position has never occurred in this game."""
from history_common import *
from hist_fallback import run, START, E_legal  # runs Run A/B once at import (prints)

print('\n--- game 2, same process, no new_game() ---')
b = chess.Board('7k/8/8/3q2P1/5P2/8/5P2/K5N1 w - - 8 44')  # game-2 start FEN, halfmove 8
SNAP.clear()
mv = get_move(b.fen(), 20000)
view = engine_rep_view(SNAP['last'], b)
print('game_hashes len at game-2 first call:', len(SNAP['last']['gh']))
print('engine move:', mv, 'score', E.last_info.get('score_cp'), 'depth', E.last_info.get('depth'))
print('g1h3 (eng_threefold, eng_revisit, pc_threefold, pc_2fold):', view['g1h3'])
print('\n--- control: same call after new_game() ---')
E.new_game(); SNAP.clear()
mv = get_move(b.fen(), 20000)
print('engine move:', mv, 'score', E.last_info.get('score_cp'), 'depth', E.last_info.get('depth'))
print('g1h3:', engine_rep_view(SNAP['last'], b)['g1h3'])

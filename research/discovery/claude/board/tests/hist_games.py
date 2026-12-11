"""Play games through agent.get_move with a repetition-seeking opponent; at every call compare
(1) engine game_hashes (as seen after set_position) with the true per-ply hash sequence and
(2) the engine's ply-1 threefold verdict for every legal move with python-chess.
Games are played back-to-back in one process WITHOUT new_game() (as agent.py does)."""
from history_common import *
import random
rng = random.Random(7)

def opp_move(b):
    # prefer moves that repeat a position; else a random quiet-ish move
    ms = list(b.legal_moves); rng.shuffle(ms)
    for m in ms:
        b.push(m); r = b.is_repetition(2); b.pop()
        if r: return m
    return ms[0]

def play(engine_white, start=chess.STARTING_FEN, plies=40, ms=1500, fallback_at=()):
    b = chess.Board(start); bad = []; gh_bad = []
    calls = 0
    while not b.is_game_over(claim_draw=False) and b.ply() < plies:
        if (b.turn == chess.WHITE) == engine_white:
            calls += 1
            SNAP.pop('last', None)
            t = 50 if calls in fallback_at else ms
            mv = get_move(b.fen(), t)
            if 'last' in SNAP:
                s = SNAP['last']
                truth = true_hashes(b)
                gh = s['gh']
                # engine history should be a suffix of the true sequence
                k = len(gh)
                if gh != truth[-k:]:
                    # find longest matching suffix
                    j = 0
                    while j < min(k, len(truth)) and gh[-1-j] == truth[-1-j]: j += 1
                    gh_bad.append((b.ply(), k, len(truth), j))
                for u, (er, ev, pr, p2) in engine_rep_view(s, b).items():
                    if er != pr: bad.append((b.ply(), b.fen(), u, 'eng3' if er else 'pc3'))
            b.push_uci(mv)
        else:
            b.push(opp_move(b))
    return b, bad, gh_bad

E.new_game()
for label, ew, fb in [('G1 engine=white', True, ()), ('G2 engine=black (no new_game)', False, ()),
                      ('G3 engine=white (no new_game), fallback at call 5', True, (5,))]:
    b, bad, gh_bad = play(ew, fallback_at=fb)
    print(label, 'plies', b.ply(), 'result', b.result(claim_draw=True), 'len(game_hashes)', len(E.game_hashes))
    print('   history != true suffix at plies (ply, len_hist, len_true, matching_suffix_len):', gh_bad[:6], '...' if len(gh_bad) > 6 else '')
    print('   threefold-verdict mismatches:', bad[:6])
    print('   moves:', ' '.join(m.uci() for m in b.move_stack))

"""Shared helpers: import agent (runs its warm-up), snapshot engine state at set_position,
and an oracle comparing the engine's repetition detector with python-chess."""
import sys, os, io, contextlib
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE); os.chdir(HERE)
import numpy as np, chess
with contextlib.redirect_stderr(io.StringIO()):
    import agent
import zboard as zb, zsearch as zs, zengine

E = agent.ENGINE
SNAP = {}
_orig_set = zengine.Engine.set_position
def _set(self, fen):
    _orig_set(self, fen)
    if self is E and 'fen' not in SNAP.get('lock', {}):
        SNAP['last'] = dict(fen=fen, hs=self.hs.copy(), st=self.st.copy(), bd=self.bd.copy(),
                            gh=list(self.game_hashes))
zengine.Engine.set_position = _set

def fen_hash(fen):
    bd, st, _, _ = zb.new_state(); zb.set_fen(bd, st, fen); return int(zb.compute_hash(bd, st))

def engine_rep_view(snap, board):
    """For each legal move: (engine says threefold-draw at ply 1, engine says revisit, pychess threefold, pychess 2-fold)."""
    out = {}
    bd, st, hs = snap['bd'].copy(), snap['st'].copy(), snap['hs'].copy()
    undo = np.zeros((zb.MAX_PLY + 2, 4), dtype=np.int32)
    st[zb.ST_PLY] = 0
    mv = np.zeros(256, dtype=np.int32)
    n = zb.gen_moves(bd, st, mv, False)
    for i in range(n):
        m = int(mv[i])
        if not zb.make_move(bd, st, undo, hs, m): continue
        hl = int(st[zb.ST_HISTLEN]); half = int(st[zb.ST_HALF])
        rep = bool(zs.is_repetition(hs, hl, 1, half)); rev = bool(zs.is_revisit(hs, hl, 1, half))
        zb.unmake_move(bd, st, undo, m)
        u = zb.move_to_uci(m)
        board.push_uci(u)
        out[u] = (rep, rev, board.is_repetition(3), board.is_repetition(2))
        board.pop()
    return out

def true_hashes(board):
    """Hashes of every position of the game (python-chess move stack replayed, engine-internal make_move convention
    is NOT used: each position hashed from its FEN)."""
    b = chess.Board(board.starting_fen) if hasattr(board,'starting_fen') else None
    c = board.copy(); hs = []
    while True:
        hs.append(fen_hash(c.fen()))
        if not c.move_stack: break
        c.pop()
    return hs[::-1]

def get_move(fen, ms):
    with contextlib.redirect_stderr(io.StringIO()):
        return agent.get_move(fen, ms)

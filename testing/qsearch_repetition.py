"""Compiled Sage EPYC repetition checks with independently replayed move histories."""

import argparse
import contextlib
import hashlib
import inspect
import json
import os
from pathlib import Path
import platform
import sys
import time

import chess


BASELINE = "5df4e2f5bfe9abeb8fe37f190eafb56ff0614f38"
NET4 = "e828d392dd77208ca1d5da81e8dfead9183acd71e94d1537035eb12f53f865e6"
CYCLE_FEN = "7k/8/7Q/8/8/8/8/K7 b - - 0 1"
CYCLE = ("h8g8", "h6g6", "g8h8", "g6h6")
ROOK_FEN = "6nk/8/8/8/8/8/8/KR6 w - - 0 1"
CROSS_NULL = ("a1a2", "h8h7", "b1b2", "g8f6", "b2b3", "0000", "b3b1", "f6g8")
AFTER_NULL = ("g8f6", "b1b2", "f6g8", "b2b1")


def emit(**record):
    print(json.dumps(record, sort_keys=True), flush=True)


class Probe:
    def __init__(self, engine, zb, ze, zs):
        self.engine, self.zb, self.ze, self.zs = engine, zb, ze, zs
        self.explicit_q_check = "check_repetition" in inspect.signature(zs.qsearch.py_func).parameters

    def position(self, fen, history=(), tree=(), *, cold=True):
        e, zb, ze = self.engine, self.zb, self.ze
        self.fen, self.history, self.tree = fen, history, tree
        if cold:
            e.new_game()
        e.game_hashes.clear()
        board = chess.Board(fen)
        assert board.is_valid(), fen
        bd, st, _, _ = zb.new_state()
        for uci in history:
            zb.set_fen(bd, st, board.fen(en_passant="fen"))
            e.game_hashes.append(int(zb.compute_hash(bd, st)))
            board.push_uci(uci)
        e.set_position(board.fen(en_passant="fen"))
        for uci in tree:
            ply = int(e.st[zb.ST_PLY])
            if uci == "0000":
                assert not board.is_check()
                zb.make_null(e.bd, e.st, e.undo, e.hs)
                board.push(chess.Move.null())
            else:
                move = chess.Move.from_uci(uci)
                assert move in board.legal_moves, (board.fen(), uci)
                count = zb.gen_moves(e.bd, e.st, e.mvbuf[ply], False)
                matches = [m for m in e.mvbuf[ply, :count] if zb.move_to_uci(m) == uci]
                assert len(matches) == 1
                assert zb.make_move(e.bd, e.st, e.undo, e.hs, matches[0])
                board.push(move)
            assert e.hs[e.st[zb.ST_HISTLEN] + ply + 1] == zb.compute_hash(e.bd, e.st)
        ze.nn_refresh(e.bd, e.acc, int(e.st[zb.ST_PLY]), e.w1, e.b1)
        self.board = board
        return board

    def score(self, *, full=False, alpha=-32000, beta=32000, depth=0):
        e, zb, zs = self.engine, self.zb, self.zs
        e.sinfo[:] = 0
        e.ss[:] = 0
        e.killers[:] = 0
        e.tinfo[0] = time.perf_counter() + 30
        head = (e.bd, e.st, e.undo, e.hs, e.mvbuf, e.scbuf)
        tail = (e.mode, e.tbl_mg, e.tbl_eg, e.acc, e.w1, e.w2, e.b2)
        timers = (e.sinfo, e.tinfo, e.tt)
        key_index = int(e.st[zb.ST_PLY] + e.st[zb.ST_HISTLEN])
        saved_board, saved_state, saved_hashes = e.bd.copy(), e.st.copy(), e.hs[:key_index + 1].copy()
        if full:
            score = zs.negamax(*head, depth, alpha, beta, *timers, e.killers, e.history,
                               e.cont, e.caphist, e.counter, e.ss, e.sbuf, e.corr, *tail, True, False)
        else:
            extra = (True,) if self.explicit_q_check else ()
            score = zs.qsearch(*head, alpha, beta, *timers, e.caphist, e.sbuf, e.corr, *tail, *extra)
        assert (e.bd == saved_board).all() and (e.st == saved_state).all()
        assert (e.hs[:key_index + 1] == saved_hashes).all()
        assert not e.sinfo[zs.SI_STOP]
        return int(score)

    def tt_slot(self):
        e, zb, zs = self.engine, self.zb, self.zs
        key = int(e.hs[e.st[zb.ST_HISTLEN] + e.st[zb.ST_PLY]])
        return key, key & zs.TT_MASK


def run(probe):
    failed = 0

    def check(name, actual, expected):
        nonlocal failed
        passed = actual == expected
        failed += not passed
        emit(case=name, actual=actual, expected=expected, passed=passed, start=probe.fen,
             game_moves=probe.history, search_moves=probe.tree, fen=probe.board.fen())

    root = probe.position(CYCLE_FEN)
    assert root.is_check() and [m.uci() for m in root.legal_moves] == [CYCLE[0]]
    probe.position(CYCLE_FEN, tree=CYCLE[:1])
    check("fresh_quiet_qsearch", probe.score() > 100, True)

    # Two occurrences in total. The first is a game position.
    board = probe.position(CYCLE_FEN, history=CYCLE, tree=CYCLE[:1])
    assert board.is_repetition(2) and not board.is_repetition(3)
    check("game_twofold_qsearch", probe.score() > 100, True)
    check("game_twofold_full_search", probe.score(full=True) > 100, True)

    # The same board reached a third time at a non-root search node.
    board = probe.position(CYCLE_FEN, history=CYCLE * 2, tree=CYCLE[:1])
    assert board.is_repetition(3)
    key, idx = probe.tt_slot()
    assert not probe.zs.tt_match(probe.engine.tt, idx, key)
    check("game_threefold_qsearch_cold", probe.score(), 0)
    check("direct_repetition_does_not_store_tt", bool(probe.zs.tt_match(probe.engine.tt, idx, key)), False)
    check("game_threefold_full_search", probe.score(full=True), 0)

    e, zs, zb = probe.engine, probe.zs, probe.zb
    probe.position(CYCLE_FEN, history=CYCLE * 2, tree=CYCLE[:1])
    key, idx = probe.tt_slot()
    zs.tt_store(e.tt, key, 0, 321, 0, zs.TT_EXACT, 1, 0, 321)
    before = e.tt[2 * idx:2 * idx + 2].copy()
    check("game_threefold_beats_warm_tt", probe.score(alpha=320, beta=321), 0)
    check("existing_tt_entry_unchanged", bool((e.tt[2 * idx:2 * idx + 2] == before).all()), True)
    board = probe.position(CYCLE_FEN, history=CYCLE, tree=CYCLE[:1], cold=False)
    check("warm_tt_usable_without_threefold", probe.score(alpha=320, beta=321), 321)

    # Root is history. An earlier strictly positive search ply is enough.
    board = probe.position(CYCLE_FEN, tree=CYCLE + CYCLE[:1])
    assert board.is_repetition(2) and not board.is_repetition(3)
    check("tree_twofold_qsearch", probe.score(), 0)
    check("tree_twofold_full_search", probe.score(full=True), 0)

    board = probe.position(CYCLE_FEN, history=CYCLE[:1], tree=CYCLE[1:] + CYCLE[:1])
    assert board.is_repetition(2) and not board.is_repetition(3)
    check("root_match_alone_not_tree_twofold", probe.score() > 100, True)

    # The checked parent has no repetition draw. Its sole quiet evasion draws.
    board = probe.position(CYCLE_FEN, history=CYCLE * 2)
    assert [m.uci() for m in board.legal_moves] == [CYCLE[0]]
    check("recursive_qsearch_game_threefold", probe.score(), 0)

    board = probe.position(CYCLE_FEN, tree=CYCLE)
    assert [m.uci() for m in board.legal_moves] == [CYCLE[0]]
    check("recursive_qsearch_tree_twofold", probe.score(), 0)

    # A parent TT entry can still contain a descendant's path-dependent result.
    probe.position(CYCLE_FEN, history=CYCLE * 2)
    repeated_parent = probe.score()
    probe.position(CYCLE_FEN, cold=False)
    warm_parent = probe.score(alpha=0, beta=1)
    probe.position(CYCLE_FEN)
    cold_parent = probe.score(alpha=0, beta=1)
    emit(observation="parent_tt_context", with_repetition=repeated_parent,
         warm_without_history=warm_parent, cold_without_history=cold_parent,
         fen=CYCLE_FEN, history_prefix=CYCLE * 2, probe_window=[0, 1])

    # An identical hash before an artificial pass is outside the current legal path.
    board = probe.position(ROOK_FEN, tree=CROSS_NULL)
    assert board.is_valid()
    key, _ = probe.tt_slot()
    assert int(e.hs[2]) == key
    check("qsearch_rejects_cross_null_match", probe.score() > 100, True)
    check("full_search_rejects_cross_null_match", probe.score(full=True) > 100, True)

    board = probe.position(ROOK_FEN, tree=("0000",) + AFTER_NULL)
    key, _ = probe.tt_slot()
    assert int(e.hs[1]) == key
    check("synthetic_null_position_is_not_a_repeat", probe.score() < -100, True)

    board = probe.position(ROOK_FEN, tree=("0000",) + AFTER_NULL * 2)
    assert int(e.hs[5]) == probe.tt_slot()[0]
    check("legal_cycle_inside_null_branch", probe.score(), 0)

    # Verify the null boundary survives nested nulls and rollback.
    probe.position(ROOK_FEN, tree=("0000",))
    saved = e.st.copy()
    zb.make_null(e.bd, e.st, e.undo, e.hs)
    zb.unmake_null(e.st, e.undo)
    check("nested_null_restores_state", bool((e.st == saved).all()), True)
    zb.unmake_null(e.st, e.undo)
    restored = e.st.copy()
    probe.position(ROOK_FEN)
    check("unmake_null_restores_root", bool((e.st == restored).all()), True)
    return failed


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--engine-dir", type=Path, required=True)
    args = parser.parse_args()
    directory = args.engine_dir.resolve()
    digest = hashlib.sha256((directory / "weights.npz").read_bytes()).hexdigest()
    assert digest == NET4, digest
    for variable in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMBA_NUM_THREADS"):
        os.environ[variable] = "1"
    os.environ["SAGE_NUMBA_CACHE"] = "0"
    sys.path.insert(0, str(directory))
    with contextlib.redirect_stdout(sys.stderr):
        import agent
        import llvmlite
        import numba
        import numpy
        import zboard
        import zeval
        import zsearch
    emit(baseline=BASELINE, weights_sha256=digest, platform=platform.system(),
         python=platform.python_version(), chess=chess.__version__, numpy=numpy.__version__,
         numba=numba.__version__, llvmlite=llvmlite.__version__,
         source_sha256={name: hashlib.sha256((directory / name).read_bytes().replace(b"\r\n", b"\n")).hexdigest()
                        for name in ("zsearch.py", "zboard.py")})
    return int(run(Probe(agent.ENGINE, zboard, zeval, zsearch)) != 0)


if __name__ == "__main__":
    sys.exit(main())

"""Compiled TT draw-context regressions on the pinned Net 4 engine."""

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


NET4 = "e828d392dd77208ca1d5da81e8dfead9183acd71e94d1537035eb12f53f865e6"
CLOCK_FEN = "8/8/8/8/8/6k1/8/KQ6 b - - {} 1"
CYCLE_FEN = "7k/8/7Q/8/8/8/8/K7 b - - {} 1"
CYCLE = ("h8g8", "h6g6", "g8h8", "g6h6")
MATE_FEN = "7k/6Q1/6K1/8/8/8/8/8 b - - 100 1"
ROOK_FEN = "6nk/8/8/8/8/8/8/KR6 w - - 0 1"
CROSS_NULL = ("a1a2", "h8h7", "b1b2", "g8f6", "b2b3", "0000", "b3b1", "f6g8")
AFTER_NULL = ("g8f6", "b1b2", "f6g8", "b2b1")


def emit(**record):
    print(json.dumps(record, sort_keys=True), flush=True)


class Probe:
    def __init__(self, engine, board, evaluation, search):
        self.e, self.zb, self.ze, self.zs = engine, board, evaluation, search
        self.q_rep = "check_repetition" in inspect.signature(search.qsearch.py_func).parameters
        self.clock_tag = "half" in inspect.signature(search.tt_store.py_func).parameters

    def position(self, fen, *, history=(), tree=(), cold=True):
        e, zb = self.e, self.zb
        if cold:
            e.new_game()
        e.corr[:] = 0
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
            move = chess.Move.from_uci(uci)
            if not move:
                assert not board.is_check()
                zb.make_null(e.bd, e.st, e.undo, e.hs)
            else:
                assert move in board.legal_moves
                assert zb.make_move(e.bd, e.st, e.undo, e.hs, self.legal_move_code(uci))
            board.push(move)
        self.ze.nn_refresh(e.bd, e.acc, int(e.st[zb.ST_PLY]), e.w1, e.b1)
        assert self.key() == zb.compute_hash(e.bd, e.st)
        self.fen = board.fen()
        return board

    def legal_move_code(self, uci):
        e, zb = self.e, self.zb
        ply = int(e.st[zb.ST_PLY])
        count = zb.gen_moves(e.bd, e.st, e.mvbuf[ply], False)
        matches = [m for m in e.mvbuf[ply, :count] if zb.move_to_uci(m) == uci]
        assert len(matches) == 1, uci
        return int(matches[0])

    def key(self):
        e, zb = self.e, self.zb
        return int(e.hs[e.st[zb.ST_HISTLEN] + e.st[zb.ST_PLY]])

    def score(self, depth, window=(-32000, 32000)):
        e, zs, zb = self.e, self.zs, self.zb
        alpha, beta = window
        e.sinfo[:] = 0
        e.ss[:] = 0
        e.killers[:] = 0
        e.tinfo[0] = time.perf_counter() + 30
        head = (e.bd, e.st, e.undo, e.hs, e.mvbuf, e.scbuf)
        timers = (e.sinfo, e.tinfo, e.tt)
        tail = (e.mode, e.tbl_mg, e.tbl_eg, e.acc, e.w1, e.w2, e.b2)
        end = int(e.st[zb.ST_PLY] + e.st[zb.ST_HISTLEN]) + 1
        saved = (e.bd.copy(), e.st.copy(), e.hs[:end].copy())
        if depth is None:
            extra = (True,) if self.q_rep else ()
            score = zs.qsearch(*head, alpha, beta, *timers, e.caphist, e.sbuf, e.corr, *tail, *extra)
        else:
            score = zs.negamax(*head, depth, alpha, beta, *timers, e.killers, e.history,
                               e.cont, e.caphist, e.counter, e.ss, e.sbuf, e.corr, *tail, True, False)
        for actual, before in zip((e.bd, e.st, e.hs[:end]), saved, strict=True):
            assert (actual == before).all()
        assert not e.sinfo[zs.SI_STOP]
        return int(score)

    def seed(self, half, score, flag, raw, move=0):
        ply = int(self.e.st[self.zb.ST_PLY])
        args = (half,) if self.clock_tag else ()
        if hasattr(self.zs, "tt_context"):
            args += (self.zs.tt_context(self.e.hs, self.e.st),)
        self.zs.tt_store(self.e.tt, self.key(), move, score, 8, flag, ply, 0, raw, *args)

    def entry(self):
        key = self.key()
        index = key & self.zs.TT_MASK
        data = int(self.e.tt[2 * index + 1])
        return {
            "match": bool(self.zs.tt_match(self.e.tt, index, key)),
            "move": data & 0x1FFFFF,
            "flag": (data >> 45) & 3,
            "half_tag": (data >> 55) & 0x7F if self.clock_tag else None,
            "raw": int(self.zs.tt_raw(self.e.tt, index)),
        }


def clock_cases(probe, required):
    for depth, phase in ((1, "negamax"), (None, "qsearch")):
        def setup(half, cold):
            return probe.position(CLOCK_FEN.format(half - 1), tree=("g3h3",), cold=cold)

        for start, target in ((1, 99), (99, 1)):
            setup(start, True)
            key = probe.key()
            fill = probe.score(depth)
            entry = probe.entry()
            assert entry["match"]
            board = setup(target, False)
            assert probe.key() == key
            window = (5000, 5001) if depth else (0, 1)
            warm = probe.score(depth, window)
            setup(target, True)
            clean = probe.score(depth, window)
            emit(case="clock_crossing", phase=phase, fill_half=start,
                 probe_half=board.halfmove_clock, fen=probe.fen, entry=entry,
                 fill=fill, warm=warm, cold=clean, equal=warm == clean)
            if required:
                assert warm == clean, (phase, start, target)


def repetition_cases(probe, required):
    for depth, phase in ((None, "qsearch"), (1, "negamax")):
        for same_clock in (False, True):
            for warm_with_history in (True, False):
                def setup(with_history, cold):
                    if with_history:
                        board = probe.position(CYCLE_FEN.format(0), history=CYCLE * 2, cold=cold)
                        assert board.is_repetition(3)
                    else:
                        board = probe.position(CYCLE_FEN.format(8 if same_clock else 0), cold=cold)
                        assert not board.is_repetition(2)
                    assert [move.uci() for move in board.legal_moves] == [CYCLE[0]]
                    return board

                fill_board = setup(warm_with_history, True)
                fill = probe.score(depth)
                entry = probe.entry()
                target = setup(not warm_with_history, False)
                window = (0, 1)
                warm = probe.score(depth, window)
                setup(not warm_with_history, True)
                clean = probe.score(depth, window)
                emit(case="ancestor_repetition", phase=phase, same_clock=same_clock,
                     fill_history=warm_with_history, fill_half=fill_board.halfmove_clock,
                     probe_half=target.halfmove_clock, fen=probe.fen, fill=fill, entry=entry,
                     warm=warm, cold=clean, equal=warm == clean)
                if required:
                    assert warm == clean, (phase, same_clock, warm_with_history)


def synthetic_cases(probe, required):
    zs = probe.zs
    marker = 2200
    for depth, phase in ((1, "negamax"), (None, "qsearch")):
        for flag, window in ((zs.TT_EXACT, (0, 1)),
                             (zs.TT_LOWER, (marker - 1, marker)),
                             (zs.TT_UPPER, (marker, marker + 1))):
            # Ordinary clocks too: the cached evaluator fades well before 99.
            board = probe.position(CLOCK_FEN.format(31), tree=("g3h3",))
            assert board.halfmove_clock == 32
            cold = probe.score(depth, window)
            probe.position(CLOCK_FEN.format(0), tree=("g3h3",))
            probe.seed(1, marker, flag, marker)
            probe.position(CLOCK_FEN.format(31), tree=("g3h3",), cold=False)
            warm = probe.score(depth, window)
            probe.position(CLOCK_FEN.format(31), tree=("g3h3",))
            probe.seed(32, marker, flag, marker)
            same = probe.score(depth, window)
            emit(case="seeded_bound", phase=phase, flag=flag, window=window, fill_half=1,
                 probe_half=32, warm=warm, cold=cold,
                 same_context=same, marker=marker, equal=warm == cold)
            if required:
                assert warm == cold, (phase, flag)
                if getattr(zs, "TT_HISTORY_POLICY", "") != "reset":
                    assert same == marker, (phase, flag)

        probe.position(CLOCK_FEN.format(98), tree=("g3h3",))
        window = (marker - 1, marker)
        cold = probe.score(depth, window)
        for clock in (1, 99):
            probe.position(CLOCK_FEN.format(clock - 1), tree=("g3h3",))
            probe.seed(clock, 0, 0, 9000)
            probe.position(CLOCK_FEN.format(98), tree=("g3h3",), cold=False)
            warm = probe.score(depth, window)
            emit(case="seeded_raw_only", phase=phase, fill_half=clock, probe_half=99,
                 warm=warm, cold=cold, equal=warm == cold)
            if required:
                assert warm == (9000 if clock == 99 else cold), (phase, clock)

    probe.position(CLOCK_FEN.format(0), tree=("g3h3",))
    probe.seed(1, marker, zs.TT_EXACT, marker, probe.legal_move_code("b1b2"))
    probe.position(CLOCK_FEN.format(31), tree=("g3h3",), cold=False)
    e = probe.e
    pv = zs.find_pv(e.bd, e.st, e.undo, e.hs, e.tt, max_len=1)
    assert pv == ["b1b2"]
    emit(case="ordering_move_at_different_clock", move=pv[0], fill_half=1, probe_half=32)
    old_move = probe.entry()["move"]
    probe.score(None, (0, 1))
    replaced = probe.entry()
    if required:
        assert replaced["half_tag"] == 32 and replaced["move"] == old_move
    emit(case="replace_deep_incompatible_entry", stored_half=replaced["half_tag"],
         kept_move=replaced["move"] == old_move)

    # A direct draw bypasses a score cached below the threshold.
    board = probe.position(CLOCK_FEN.format(98), tree=("g3h3",))
    probe.seed(board.halfmove_clock, marker, zs.TT_EXACT, marker)
    probe.position(CLOCK_FEN.format(99), tree=("g3h3",), cold=False)
    for depth, phase in ((1, "negamax"), (None, "qsearch")):
        warm = probe.score(depth, (0, 1))
        assert warm == 0
        emit(case="clock_100", phase=phase, warm=warm, cold=0, equal=True)

    # The baseline's full-search mate precedence should survive a TT change.
    board = probe.position("7k/5Q2/6K1/8/8/8/8/8 w - - 99 1", tree=("f7g7",))
    assert board.fen() == MATE_FEN and board.is_checkmate()
    warm = probe.score(1)
    assert warm == -zs.MATE + 1
    emit(case="negamax_mate_100", phase="negamax", score=warm)


def roles(probe):
    e, zs, zb = probe.e, probe.zs, probe.zb

    def repeated():
        return zs.is_repetition(e.hs, e.st[zb.ST_HISTLEN], e.st[zb.ST_PLY],
                                e.st[zb.ST_HALF], e.st[zb.ST_REP_START])

    for depth, phase in ((1, "negamax"), (None, "qsearch")):
        board = probe.position(CYCLE_FEN.format(0), history=CYCLE, tree=CYCLE[:1])
        assert board.is_repetition(2) and not board.is_repetition(3)
        game_score = probe.score(depth)
        game_context = zs.tt_context(e.hs, e.st) if hasattr(zs, "tt_context") else None
        board = probe.position(CYCLE_FEN.format(0), tree=CYCLE + CYCLE[:1])
        assert board.is_repetition(2) and not board.is_repetition(3)
        tree_context = zs.tt_context(e.hs, e.st) if hasattr(zs, "tt_context") else None
        probe.seed(5, 321, zs.TT_EXACT, zs.EVAL_NONE)
        tree_score = probe.score(depth, (320, 321))
        assert game_score > 100 and tree_score == 0
        if getattr(zs, "TT_HISTORY_POLICY", "") == "fingerprint":
            assert game_context != tree_context
        emit(case="game_and_tree_twofold", phase=phase, game_score=game_score,
             tree_score=tree_score, game_context=game_context, tree_context=tree_context)

        probe.position(ROOK_FEN, tree=CROSS_NULL)
        assert int(e.hs[2]) == probe.key()
        assert not repeated()
        cross_score = probe.score(depth)
        probe.position(ROOK_FEN, tree=("0000",) + AFTER_NULL)
        assert int(e.hs[1]) == probe.key()
        assert not repeated()
        synthetic_score = probe.score(depth)
        if depth is None:
            assert cross_score > 100 and synthetic_score < -100
        probe.position(ROOK_FEN, tree=("0000",) + AFTER_NULL * 2)
        assert int(e.hs[5]) == probe.key()
        assert repeated() and probe.score(depth) == 0
        emit(case="null_boundary", phase=phase, excludes_cross_and_synthetic=True,
             keeps_legal_cycle=True, cross_score=cross_score, synthetic_score=synthetic_score)

    if hasattr(zs, "tt_context"):
        board = probe.position(ROOK_FEN, tree=("0000",))
        before = e.st.copy()
        synthetic = zs.tt_context(e.hs, e.st)
        zb.make_null(e.bd, e.st, e.undo, e.hs)
        zb.unmake_null(e.st, e.undo)
        assert (e.st == before).all() and zs.tt_context(e.hs, e.st) == synthetic
        assert getattr(zs, "TT_HISTORY_POLICY") != "reset" or synthetic == 0
        board.halfmove_clock = int(e.st[zb.ST_HALF])
        probe.position(board.fen())
        root_context = zs.tt_context(e.hs, e.st)
        pawn_start = "6nk/8/8/8/8/8/1P6/1K6 w - - {} 1"
        probe.position(pawn_start.format(0), tree=("b2b3",))
        fresh_clock = zs.tt_context(e.hs, e.st)
        probe.position(pawn_start.format(45), tree=("b2b3",))
        assert zs.tt_context(e.hs, e.st) == fresh_clock
        if getattr(zs, "TT_HISTORY_POLICY") == "reset":
            assert fresh_clock == 1
        else:
            assert len({synthetic, root_context, fresh_clock}) == 3
        emit(case="context_at_null_and_reset", synthetic=synthetic, root=root_context,
             zeroing=fresh_clock)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--engine-dir", required=True, type=Path)
    parser.add_argument("--cases", nargs="+", default=["clock", "repetition", "synthetic"],
                        choices=["clock", "repetition", "synthetic", "roles"])
    parser.add_argument("--require-clock-guard", action="store_true")
    parser.add_argument("--require-history-guard", action="store_true")
    args = parser.parse_args()
    directory = args.engine_dir.resolve()
    digest = hashlib.sha256((directory / "weights.npz").read_bytes()).hexdigest()
    assert digest == NET4, digest
    for variable in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMBA_NUM_THREADS"):
        os.environ[variable] = "1"
    os.environ["SAGE_NUMBA_CACHE"] = "0"
    os.environ.pop("SAGE_PARAMS", None)
    sys.path.insert(0, str(directory))
    with contextlib.redirect_stdout(sys.stderr):
        import agent
        import llvmlite
        import numba
        import numpy
        import zboard
        import zeval
        import zsearch
    emit(weights_sha256=digest, platform=platform.system(), python=platform.python_version(),
         chess=chess.__version__, numpy=numpy.__version__, numba=numba.__version__,
         llvmlite=llvmlite.__version__,
         source_sha256={name: hashlib.sha256((directory / name).read_bytes().replace(b"\r\n", b"\n")).hexdigest()
                        for name in ("zsearch.py", "zboard.py", "zeval.py")})
    probe = Probe(agent.ENGINE, zboard, zeval, zsearch)
    if "clock" in args.cases:
        clock_cases(probe, args.require_clock_guard)
    if "repetition" in args.cases:
        repetition_cases(probe, args.require_history_guard)
    if "synthetic" in args.cases:
        synthetic_cases(probe, args.require_clock_guard)
    if "roles" in args.cases:
        roles(probe)


if __name__ == "__main__":
    main()

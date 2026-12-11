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
            ply = int(e.st[zb.ST_PLY])
            assert move in board.legal_moves
            count = zb.gen_moves(e.bd, e.st, e.mvbuf[ply], False)
            matches = [m for m in e.mvbuf[ply, :count] if zb.move_to_uci(m) == uci]
            assert len(matches) == 1
            assert zb.make_move(e.bd, e.st, e.undo, e.hs, matches[0])
            board.push(move)
        self.ze.nn_refresh(e.bd, e.acc, int(e.st[zb.ST_PLY]), e.w1, e.b1)
        assert self.key() == zb.compute_hash(e.bd, e.st)
        self.fen = board.fen()
        return board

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
        self.zs.tt_store(self.e.tt, self.key(), move, score, 8, flag, ply, 0, raw, *args)

    def entry(self):
        key = self.key()
        index = key & self.zs.TT_MASK
        data = int(self.e.tt[2 * index + 1])
        return {
            "match": bool(self.zs.tt_match(self.e.tt, index, key)),
            "move": data & 0x1FFFFF,
            "flag": (data >> 45) & 3,
            "raw": int(self.zs.tt_raw(self.e.tt, index)),
        }


def clock_cases(probe):
    for depth, phase in ((1, "negamax"), (None, "qsearch")):
        for start, target in ((0, 99), (99, 0)):
            setup = lambda half, cold: probe.position(CLOCK_FEN.format(max(0, half - 1)),
                                                        tree=("g3h3",), cold=cold)
            # Start at 0 for the reverse warm fill without inventing a negative FEN clock.
            # The legal child has halfmove 1. The other child has halfmove 99.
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
            emit(case="clock_crossing", phase=phase, fill_half=max(1, start),
                 probe_half=board.halfmove_clock, fen=probe.fen, entry=entry,
                 fill=fill, warm=warm, cold=clean, equal=warm == clean)


def repetition_cases(probe):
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


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--engine-dir", required=True, type=Path)
    parser.add_argument("--cases", nargs="+", default=["clock", "repetition"],
                        choices=["clock", "repetition"])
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
        clock_cases(probe)
    if "repetition" in args.cases:
        repetition_cases(probe)


if __name__ == "__main__":
    main()

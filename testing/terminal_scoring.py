"""Compiled terminal regressions and fixed-depth measurements for sage_epyc."""

import argparse
import contextlib
import hashlib
import json
import os
from pathlib import Path
import platform
import random
import sys
import time

import chess


STALEMATE = "7k/5Q2/6K1/8/8/8/8/8 b - - 0 1"
MATE = "7k/6Q1/6K1/8/8/8/8/8 b - - 0 1"
MATE_100 = MATE.replace(" 0 1", " 100 1")
EVASION = "7k/7Q/8/8/8/8/8/K7 b - - 0 1"
QUIET_ONLY = "7k/8/8/8/8/8/6K1/1Q6 b - - 0 1"
MATE_OR_DRAW = "7k/8/5KQ1/8/8/8/8/8 w - - 99 1"
BENCH = {
    "start": chess.STARTING_FEN,
    "castling": "r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1",
    "sharp": "r3k2r/Pppp1ppp/1b3nbN/nP6/BBP1P3/q4N2/Pp1P2PP/R2Q1RK1 w kq - 0 1",
    "rook": "8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 w - - 0 1",
    "conversion": "8/8/8/8/8/7k/8/KQ6 w - - 0 1",
}
NET4 = "e828d392dd77208ca1d5da81e8dfead9183acd71e94d1537035eb12f53f865e6"
BASELINE = "5df4e2f5bfe9abeb8fe37f190eafb56ff0614f38"


def emit(**values):
    print(json.dumps(values, sort_keys=True), flush=True)


def regression(engine, zb, ze, zs):
    failures = 0
    for fen in (STALEMATE, MATE, MATE_100, EVASION, QUIET_ONLY, MATE_OR_DRAW):
        assert chess.Board(fen).is_valid(), fen
    assert chess.Board(STALEMATE).is_stalemate()
    assert chess.Board(MATE).is_checkmate()
    assert chess.Board(MATE_100).is_checkmate()
    assert chess.Board(EVASION).is_check() and chess.Board(EVASION).legal_moves.count() == 1
    quiet = chess.Board(QUIET_ONLY)
    assert any(quiet.legal_moves) and not any(quiet.is_capture(m) for m in quiet.legal_moves)

    def check(name, actual, expected=None, condition=None):
        nonlocal failures
        ok = actual == expected if condition is None else bool(condition)
        failures += not ok
        emit(case=name, actual=actual, expected=expected, passed=ok)

    def score(fen, depth=0, alpha=-32000, beta=32000, ply=1, cold=True):
        if cold:
            engine.new_game()
        else:
            engine.game_hashes.clear()
        engine.set_position(fen)
        engine.st[zb.ST_PLY] = ply
        engine.hs[ply] = zb.compute_hash(engine.bd, engine.st)
        ze.nn_refresh(engine.bd, engine.acc, ply, engine.w1, engine.b1)
        engine.sinfo[:] = 0
        engine.ss[:] = 0
        engine.killers[:] = 0
        engine.tinfo[0] = time.perf_counter() + 30
        before_compare = engine.bd.copy(), engine.st.copy(), int(engine.hs[ply])
        common = (engine.bd, engine.st, engine.undo, engine.hs, engine.mvbuf, engine.scbuf)
        tail = (engine.mode, engine.tbl_mg, engine.tbl_eg, engine.acc, engine.w1, engine.w2, engine.b2)
        timing = (engine.sinfo, engine.tinfo, engine.tt)
        if depth:
            value = zs.negamax(*common, depth, alpha, beta, *timing, engine.killers,
                               engine.history, engine.cont, engine.caphist, engine.counter,
                               engine.ss, engine.sbuf, engine.corr, *tail, True, False)
        else:
            value = zs.qsearch(*common, alpha, beta, *timing, engine.caphist,
                               engine.sbuf, engine.corr, *tail)
        assert (engine.bd == before_compare[0]).all() and (engine.st == before_compare[1]).all()
        assert engine.hs[ply] == before_compare[2] and not engine.sinfo[zs.SI_STOP]
        return int(value)

    check("qsearch_stalemate_cold", score(STALEMATE), 0)
    check("qsearch_stalemate_warm", score(STALEMATE, alpha=-20001, beta=-20000, cold=False), 0)
    check("qsearch_stalemate_stand_pat_cutoff", score(STALEMATE, alpha=-20001, beta=-20000), 0)
    check("negamax_stalemate_reverse_futility", score(STALEMATE, 1, -20001, -20000), 0)
    null_stalemate = "r7/8/8/8/8/1q6/B1k5/K7 w - - 0 1"
    assert chess.Board(null_stalemate).is_stalemate()
    check("negamax_stalemate_null_move", score(null_stalemate, zs.RFP_DEPTH + 1, -20001, -20000), 0)
    check("qsearch_mate", score(MATE), -zs.MATE + 1)
    check("qsearch_mate_at_rule50", score(MATE_100), -zs.MATE + 1)
    check("negamax_mate_at_rule50", score(MATE_100, 1), -zs.MATE + 1)
    check("qsearch_stalemate_at_ply_cap", score(STALEMATE, ply=120), 0)
    check("negamax_mate_at_ply_cap", score(MATE, depth=1, ply=120), -zs.MATE + 120)
    result = score(EVASION)
    check("qsearch_legal_evasion", result, "outside mate range", abs(result) < zs.MATE_BOUND)
    check("qsearch_rule50_with_legal_evasion", score(EVASION.replace(" 0 1", " 100 1")), 0)
    result = score(QUIET_ONLY)
    check("qsearch_quiet_nonterminal", result, "negative, outside mate range", -zs.MATE_BOUND < result < 0)
    board = chess.Board(MATE_OR_DRAW)
    mate_moves, stalemate_moves = [], []
    for move in list(board.legal_moves):
        board.push(move)
        if board.is_checkmate():
            mate_moves.append(move.uci())
        if board.is_stalemate():
            stalemate_moves.append(move.uci())
        board.pop()
    assert mate_moves and stalemate_moves
    engine.new_game()
    move, value, _ = engine.search(MATE_OR_DRAW, 30_000, 30_000, max_depth=2)
    check("parent_prefers_mate_to_stalemate_at_rule50", [move, value],
          [mate_moves[0], zs.MATE - 1], move in mate_moves and value == zs.MATE - 1)
    # Cross-check the fast witness against a legal-move oracle on non-check
    # positions, including pinned pawns, promotions, and an en-passant target.
    probe = getattr(zs, "quiet_has_legal_move", zs.has_legal_move)
    rng = random.Random(16371)
    starts = [*BENCH.values(), STALEMATE, null_stalemate,
              "k3r3/8/8/3pP3/8/8/8/4K3 w - d6 0 1",
              "4k2r/6P1/8/8/8/8/8/4K3 w - - 0 1"]
    checked, mismatches = 0, []
    for i in range(32):
        board = chess.Board(starts[i % len(starts)])
        bd, st, undo, hs = zb.new_state()
        for _ in range(48):
            moves = list(board.legal_moves)
            if not board.is_check():
                fen = board.fen(en_passant="fen")
                zb.set_fen(bd, st, fen)
                hs[0] = zb.compute_hash(bd, st)
                bd_before, st_before = bd.copy(), st.copy()
                legal = bool(probe(bd, st, undo, hs, engine.mvbuf[0]))
                checked += 1
                if legal != bool(moves) or not (bd == bd_before).all() or not (st == st_before).all():
                    mismatches.append(fen)
            if not moves:
                break
            board.push(rng.choice(moves))
    check("quiet_legality_oracle", {"positions": checked, "mismatches": mismatches},
          "zero mismatches and board/state restored", checked > 800 and not mismatches)
    return failures


def benchmark(engine, zs, depth, rounds):
    for fen in BENCH.values():
        assert chess.Board(fen).is_valid(), fen
        engine.new_game()
        engine.search(fen, 30_000, 30_000, max_depth=4, allow_rescue=False)
    for i in range(rounds):
        for name, fen in BENCH.items():
            engine.new_game()
            start = time.perf_counter()
            move, score, reached = engine.search(fen, 30_000, 30_000, max_depth=depth, allow_rescue=False)
            elapsed = time.perf_counter() - start
            assert reached == depth and not engine.sinfo[zs.SI_STOP], (name, reached)
            assert chess.Move.from_uci(move) in chess.Board(fen).legal_moves
            emit(case=name, fen=fen, round=i + 1, depth=reached, nodes=int(engine.sinfo[zs.SI_NODES]),
                 seconds=elapsed, move=move, score=score)


def pin_cpu(cpu):
    if sys.platform == "win32":
        import ctypes

        if not ctypes.windll.kernel32.SetProcessAffinityMask(ctypes.c_void_p(-1), ctypes.c_size_t(1 << cpu)):
            raise OSError(f"cannot pin CPU {cpu}")
    else:
        os.sched_setaffinity(0, {cpu})


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=("regression", "bench"))
    parser.add_argument("--engine-dir", type=Path, required=True)
    parser.add_argument("--depth", type=int, default=9)
    parser.add_argument("--rounds", type=int, default=4)
    parser.add_argument("--cpu", type=int)
    args = parser.parse_args()
    if args.cpu is not None:
        pin_cpu(args.cpu)
    directory = args.engine_dir.resolve()
    weights = directory / "weights.npz"
    digest = hashlib.sha256(weights.read_bytes()).hexdigest()
    assert digest == NET4, digest
    for variable in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMBA_NUM_THREADS"):
        os.environ[variable] = "1"
    os.environ["SAGE_NUMBA_CACHE"] = "0"
    sys.path.insert(0, str(directory))
    start = time.perf_counter()
    with contextlib.redirect_stdout(sys.stderr):
        import agent
        import numba
        import llvmlite
        import numpy
        import zboard
        import zeval
        import zsearch
    initialization = time.perf_counter() - start
    emit(mode=args.mode, baseline=BASELINE, weights_sha256=digest,
         source_sha256=hashlib.sha256((directory / "zsearch.py").read_bytes().replace(b"\r\n", b"\n")).hexdigest(),
         python=platform.python_version(), platform=platform.system(), numba=numba.__version__,
         numpy=numpy.__version__, llvmlite=llvmlite.__version__, chess=chess.__version__,
         initialization_seconds=initialization, cpu=args.cpu)
    if args.mode == "regression":
        return int(regression(agent.ENGINE, zboard, zeval, zsearch) != 0)
    benchmark(agent.ENGINE, zsearch, args.depth, args.rounds)
    return 0


if __name__ == "__main__":
    sys.exit(main())

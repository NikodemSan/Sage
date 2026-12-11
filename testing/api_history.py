"""Exercise Sage EPYC's public get_move and compare with a python-chess replay."""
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

BASE = "5df4e2f5bfe9abeb8fe37f190eafb56ff0614f38"
NET4 = "e828d392dd77208ca1d5da81e8dfead9183acd71e94d1537035eb12f53f865e6"
FORCED = "7k/8/7Q/8/8/8/PP6/K7 b - - 0 1"
TABLEBASE = "7k/8/8/8/8/1Q6/K7/8 w - - 0 1"
CYCLE = "7k/8/8/3q2P1/5P2/8/5P2/K5N1 w - - 0 40"


def emit(**row):
    print(json.dumps(row, sort_keys=True), flush=True)


def hash_board(zb, board):
    bd, st, _, _ = zb.new_state()
    zb.set_fen(bd, st, board.fen(en_passant="fen"))
    return int(zb.compute_hash(bd, st))


def regression(agent, zb, zs):
    e = agent.ENGINE
    failed = checks = 0

    def check(name, actual, expected, **data):
        nonlocal failed, checks
        ok = actual == expected
        checks += 1
        failed += not ok
        emit(case=name, actual=actual, expected=expected, passed=ok, **data)

    def call(board, clock, trace, label, path=None):
        fen = board.fen(en_passant="fen")
        trace.append(hash_board(zb, board))
        uci = agent.get_move(fen, clock)
        move = chess.Move.from_uci(uci)
        assert move in board.legal_moves, (fen, uci)
        if path is not None:
            assert e.last_info.get(path), (path, e.last_info)
        board.push(move)
        trace.append(hash_board(zb, board))
        check(label, list(e.game_hashes), trace.copy(), fen=fen, move=uci, clock_ms=clock)

    for name, fen, clock, path in (
        ("low_clock", chess.STARTING_FEN, 99, "fallback"),
        ("forced_low_clock", FORCED, 99, "forced_move"),
        ("forced_search", FORCED, 250, "forced_move"),
        ("real_tablebase", TABLEBASE, 250, "tablebase"),
        ("ordinary_search", chess.STARTING_FEN, 250, None),
        ("en_passant_position", "k7/8/8/3pP3/8/8/8/4K3 w - d6 0 1", 99, "fallback"),
        ("promotion_position", "k7/5P2/8/8/8/8/8/7K w - - 0 1", 99, "fallback"),
    ):
        e.new_game()
        board = chess.Board(fen)
        assert board.is_valid()
        call(board, clock, [], name, path)

    for name, fen, clocks in (
        ("retry_search", chess.STARTING_FEN, (250, 250)),
        ("retry_low_to_search", chess.STARTING_FEN, (99, 250)),
        ("retry_search_to_low", chess.STARTING_FEN, (250, 99)),
        ("retry_tablebase", TABLEBASE, (250, 99)),
        ("retry_forced", FORCED, (250, 250)),
    ):
        e.new_game()
        call(chess.Board(fen), clocks[0], [], name + "_first")
        call(chess.Board(fen), clocks[1], [], name + "_latest")

    e.new_game()
    board = chess.Board()
    rng = random.Random(51279)
    trace = []
    for i, clock in enumerate((99, 250, 250, 8, 250, 99)):
        call(board, clock, trace, f"mixed_{i}")
        if board.is_game_over():
            break
        board.push(rng.choice(list(board.legal_moves)))

    e.new_game()
    board = chess.Board(CYCLE)
    trace = []
    for i, opponent in enumerate(("h8g8", "g8h8") * 2):
        call(board, 50, trace, f"cycle_low_clock_{i}", "fallback")
        board.push_uci(opponent)
    assert board.is_repetition(3)
    e.set_position(board.fen(en_passant="fen"))
    turn = chess.Move.from_uci("g1h3")
    assert turn in board.legal_moves
    board.push(turn)
    assert board.is_repetition(3)
    n = zb.gen_moves(e.bd, e.st, e.mvbuf[0], False)
    m = next(m for m in e.mvbuf[0, :n] if zb.move_to_uci(m) == "g1h3")
    assert zb.make_move(e.bd, e.st, e.undo, e.hs, m)
    check("compiled_threefold_after_low_clock_cycle",
          bool(zs.is_repetition(e.hs, e.st[zb.ST_HISTLEN], 1, e.st[zb.ST_HALF])),
          board.is_repetition(3), fen=board.fen())
    zb.unmake_move(e.bd, e.st, e.undo, m)

    saved = e.game_hashes.copy()
    try:
        agent.get_move("7k/6Q1/6K1/8/8/8/8/8 b - - 0 1", 250)
    except ValueError:
        check("terminal_exception_preserves_history", e.game_hashes, saved)
    else:
        check("terminal_exception", "returned", "ValueError")
    e.new_game()
    call(chess.Board(), 250, [], "first_move_after_explicit_reset")
    emit(summary={"checks": checks, "failed": failed})
    return int(failed != 0)


def latency(agent, trials):
    e = agent.ENGINE
    for case, fen, clock in (("fallback_start", chess.STARTING_FEN, 99),
                             ("fallback_forced", FORCED, 99),
                             ("tablebase", TABLEBASE, 250)):
        for _ in range(5):
            agent.get_move(fen, clock)
        for n in range(trials):
            e.game_hashes.clear()
            e.last_fen = ""
            start = time.perf_counter_ns()
            move = agent.get_move(fen, clock)
            elapsed = time.perf_counter_ns() - start
            emit(case=case, sample=n, ns=elapsed, move=move)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=("regression", "latency"))
    parser.add_argument("--engine-dir", type=Path, required=True)
    parser.add_argument("--trials", type=int, default=200)
    args = parser.parse_args()
    eng = args.engine_dir.resolve()
    weights = hashlib.sha256((eng / "weights.npz").read_bytes()).hexdigest()
    assert weights == NET4, weights
    os.environ["SAGE_NUMBA_CACHE"] = "0"
    sys.path.insert(0, str(eng))
    with contextlib.redirect_stdout(sys.stderr):
        import agent
        import llvmlite
        import numba
        import numpy
        import zboard
        import zsearch
    assert agent.TB is not None, "The shipped Syzygy tables are needed for this test"
    emit(baseline=BASE, weights_sha256=weights, platform=platform.system(), python=platform.python_version(),
         chess=chess.__version__, numpy=numpy.__version__, numba=numba.__version__, llvmlite=llvmlite.__version__,
         source_sha256={name: hashlib.sha256((eng / name).read_bytes().replace(b"\r\n", b"\n")).hexdigest()
                        for name in ("agent.py", "zengine.py")})
    if args.mode == "regression":
        return regression(agent, zboard, zsearch)
    with open(os.devnull, "w", encoding="utf-8") as silent, contextlib.redirect_stderr(silent):
        latency(agent, args.trials)
    return 0


if __name__ == "__main__":
    sys.exit(main())

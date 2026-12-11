"""Compiled hash checks against python-chess on pinned Sage EPYC."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import random
import sys

import chess

BASE = "5df4e2f5bfe9abeb8fe37f190eafb56ff0614f38"
NET4 = "e828d392dd77208ca1d5da81e8dfead9183acd71e94d1537035eb12f53f865e6"
CASES = {
    "file_pin": ("k3r3/3p4/8/4P3/8/8/8/4K3 b - - 0 1", "d7d5", 1, 0),
    "rank_pin": ("k7/5p2/8/r5PK/8/8/8/8 b - - 0 1", "f7f5", 1, 0),
    "diagonal_pin": ("k6b/3p4/8/4P3/8/2K5/8/8 b - - 0 1", "d7d5", 1, 0),
    "either_capture": ("k7/3p4/8/2P1P3/8/8/8/4K3 b - - 0 1", "d7d5", 2, 2),
    "one_of_two": ("k3r3/3p4/8/2P1P3/8/8/8/4K3 b - - 0 1", "d7d5", 2, 1),
    "check_evasion": ("k7/3p4/8/4P3/4K3/8/8/8 b - - 0 1", "d7d5", 1, 1),
    "no_capturer": (chess.STARTING_FEN, "e2e4", 0, 0),
}


def emit(**row):
    print(json.dumps(row, sort_keys=True), flush=True)


def load(zb, fen):
    bd, st, undo, hs = zb.new_state()
    zb.set_fen(bd, st, fen)
    hs[0] = zb.compute_hash(bd, st)
    return bd, st, undo, hs


def no_ep(board):
    stripped = board.copy(stack=False)
    stripped.ep_square = None
    return stripped.fen()


def test(zb, np):
    totals = {"checked": 0, "failed": 0}

    def check(name, actual, expected, fen=None, verbose=True):
        passed = actual == expected
        totals["checked"] += 1
        totals["failed"] += not passed
        if verbose or not passed:
            emit(case=name, actual=actual, expected=expected, passed=passed, fen=fen)

    def snapshot(state):
        bd, st, _, hs = state
        return bd.copy(), st.copy(), hs[:int(st[zb.ST_HISTLEN] + st[zb.ST_PLY]) + 1].copy()

    def restored(state, saved):
        return all(np.array_equal(a, b) for a, b in zip(snapshot(state), saved))

    def current(state):
        _, st, _, hs = state
        return int(hs[st[zb.ST_HISTLEN] + st[zb.ST_PLY]])

    def compare(state, board, name, verbose=True):
        bd, st, _, _ = state
        fen = board.fen(en_passant="fen")
        got = current(state)
        check(name + "_recompute", got, int(zb.compute_hash(bd, st)), fen, verbose)
        check(name + "_initialisation", got, current(load(zb, fen)), fen, verbose)
        if board.ep_square is not None:
            check(name + "_oracle_identity", got != current(load(zb, no_ep(board))),
                  board.has_legal_en_passant(), fen, verbose)

    buf = np.zeros(256, dtype=np.int32)
    rng = random.Random(41751)
    checked_ep = 0
    for name, (initial, push, pseudo, legal) in CASES.items():
        for mirror in (False, True):
            board = chess.Board(initial)
            move = chess.Move.from_uci(push)
            if mirror:
                board = board.mirror()
                move = chess.Move(chess.square_mirror(move.from_square), chess.square_mirror(move.to_square))
            case = name + ("_black_capture" if mirror else "_white_capture")
            assert board.is_valid() and move in board.legal_moves
            state = load(zb, board.fen())
            bd, st, undo, hs = state
            saved = snapshot(state)
            n = zb.gen_moves(bd, st, buf, False)
            engine_move = next(m for m in buf[:n] if zb.move_to_uci(m) == move.uci())
            assert zb.make_move(*state, engine_move)
            board.push(move)
            fen = board.fen(en_passant="fen")
            emit(fixture=case, parent=board.root().fen(), double_push=move.uci(), fen=fen)
            assert board.is_valid()
            assert sum(1 for _ in board.generate_pseudo_legal_ep()) == pseudo
            assert sum(1 for _ in board.generate_legal_ep()) == legal
            compare(state, board, case)
            n = zb.gen_moves(bd, st, buf, False)
            got_moves = []
            post_push = snapshot(state)
            for m in buf[:n].copy():
                if zb.make_move(*state, m):
                    uci = zb.move_to_uci(m)
                    got_moves.append(uci)
                    board.push_uci(uci)
                    compare(state, board, case + "_child", False)
                    board.pop()
                    zb.unmake_move(bd, st, undo, m)
                check(case + "_move_undo", restored(state, post_push), True, fen, False)
            check(case + "_legal_moves", sorted(got_moves), sorted(m.uci() for m in board.legal_moves), fen)
            # Null moves are a search operation, so exercise only non-check positions.
            if not board.is_check():
                zb.make_null(*state)
                board.push(chess.Move.null())
                compare(state, board, case + "_null")
                board.pop()
                zb.unmake_null(st, undo)
                check(case + "_null_undo", restored(state, post_push), True, fen)
            zb.unmake_move(bd, st, undo, engine_move)
            check(case + "_double_push_undo", restored(state, saved), True, fen)

    positions = 0
    for game in range(36):
        board = chess.Board()
        state = load(zb, board.fen())
        bd, st, undo, hs = state
        stack = []
        for _ in range(80):
            legal = list(board.legal_moves)
            if not legal:
                break
            # Sample ordinary play and bias some games toward pawn double pushes.
            if game % 2:
                pushes = [m for m in legal if board.piece_type_at(m.from_square) == chess.PAWN
                          and abs(m.to_square - m.from_square) == 16]
                if pushes and rng.random() < 0.7:
                    legal = pushes
            move = rng.choice(legal)
            n = zb.gen_moves(bd, st, buf, False)
            m = next(m for m in buf[:n] if zb.move_to_uci(m) == move.uci())
            stack.append((m, snapshot(state)))
            assert zb.make_move(*state, m)
            board.push(move)
            compare(state, board, "random", False)
            positions += 1
            checked_ep += board.ep_square is not None
        for m, saved in reversed(stack):
            zb.unmake_move(bd, st, undo, m)
            board.pop()
            check("random_undo", restored(state, saved), True, board.fen(), False)
    emit(summary=totals, random_positions=positions, random_ep_targets=checked_ep, seed=41751)
    return int(totals["failed"] != 0)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--engine-dir", type=Path, required=True)
    args = parser.parse_args()
    p = args.engine_dir.resolve()
    net = hashlib.sha256((p / "weights.npz").read_bytes()).hexdigest()
    assert net == NET4, net
    os.environ["SAGE_NUMBA_CACHE"] = "0"
    sys.path.insert(0, str(p))
    import llvmlite
    import numba
    import numpy as np
    import zboard as zb
    emit(baseline=BASE, weights_sha256=net, platform=platform.system(),
         python=platform.python_version(), chess=chess.__version__, numpy=np.__version__,
         numba=numba.__version__, llvmlite=llvmlite.__version__,
         board_sha256=hashlib.sha256((p / "zboard.py").read_bytes().replace(b"\r\n", b"\n")).hexdigest())
    return test(zb, np)


if __name__ == "__main__":
    sys.exit(main())

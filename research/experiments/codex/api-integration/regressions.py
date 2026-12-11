"""Exercise the pinned regressions and the combined public API history path."""

import argparse
from contextlib import redirect_stdout
import hashlib
import json
import os
from pathlib import Path
import runpy
import sys

import chess
import numpy as np

from screen import engine_hashes, pilot


def emit(**row):
    print(json.dumps(row, sort_keys=True), flush=True)


def interactive_checks(agent, zb, zs, ze, api, tt):
    engine = agent.ENGINE
    key = lambda board: api["hash_board"](zb, board)

    def received(board, expected, clock, trace):
        fen = board.fen(en_passant="fen")
        move = agent.get_move(fen, clock)
        assert move == expected
        assert chess.Move.from_uci(move) in board.legal_moves
        trace.append(key(board))
        board.push_uci(move)
        trace.append(key(board))
        assert engine.game_hashes == trace
        return move

    engine.new_game()
    pinned = chess.Board("k3r3/3p4/8/4P3/8/8/8/4K3 b - - 0 1")
    pinned.push_uci("d7d5")
    assert pinned.has_pseudo_legal_en_passant() and not pinned.has_legal_en_passant()
    canonical = chess.Board(pinned.fen())
    assert key(pinned) == key(canonical)
    actual = next(iter(pinned.legal_moves)).uci()
    raw_fen = pinned.fen(en_passant="fen")
    recorded = []
    received(pinned, actual, 99, recorded)
    received(chess.Board(raw_fen), actual, 99, [])
    emit(case="illegal_ep_public_fallback_and_exact_retry", fen=raw_fen, move=actual,
         last_history_length=len(engine.game_hashes), identity_matches=key(canonical) == recorded[0])
    agent.get_move(canonical.fen(), 99)
    emit(case="equivalent_fen_retry_limit", history_length=len(engine.game_hashes),
         note="API history identifies exact input-string retries; public starter sends the canonical FEN.")

    forced = chess.Board("8/3p4/2k5/4PP2/3PKP2/3PPP2/8/8 b - - 0 39")
    forced.push_uci("d7d5")
    forced_fen = forced.fen()
    assert [m.uci() for m in forced.legal_moves] == ["e5d6"]
    assert key(forced) != key(chess.Board(forced_fen.replace(" d6 ", " - ")))
    for clock in (99, 250):
        engine.new_game()
        received(chess.Board(forced_fen), "e5d6", clock, [])
        assert engine.last_info["forced_move"]
        emit(case="forced_legal_ep_return", clock=clock, fen=forced_fen,
             history_length=len(engine.game_hashes))

    engine.new_game()
    board = chess.Board("5k2/8/7Q/8/8/8/8/K7 b - - 0 1")
    initial = board.fen()
    public_moves, trace = [], []
    for own, other in (("f8g8", "h6g6"), ("g8h8", "g6h6"),
                       ("h8g8", "h6g6"), ("g8h8", "g6h6")):
        assert not board.is_repetition(3)
        public_moves.append(received(board, own, 50, trace))
        assert chess.Move.from_uci(other) in board.legal_moves
        board.push_uci(other)
        public_moves.append(other)
    assert board.is_repetition(2) and not board.is_repetition(3)
    root = board.fen()
    assert [m.uci() for m in board.legal_moves] == ["h8g8"]
    engine.set_position(root)
    assert engine.game_hashes == trace + [key(board)]
    oracle = board.copy()
    oracle.push_uci("h8g8")
    assert oracle.is_repetition(3)
    probe = tt["Probe"](engine, zb, ze, zs)
    checked_play = probe.score(None)
    assert checked_play == 0
    engine.game_hashes.clear()
    engine.set_position(root)
    warm = probe.score(None, (0, 1))
    engine.new_game()
    engine.set_position(root)
    cold = probe.score(None, (0, 1))
    assert warm == 0 and cold < -100
    emit(case="public_history_into_search", initial=initial, played=public_moves,
         probed_evasion="h8g8", root_fen=root, game_threefold_after_evasion=True,
         qsearch_score=checked_play, no_history_same_clock_warm=warm, no_history_cold=cold)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("scratch", type=Path)
    parser.add_argument("variant", choices=("combination", "combination-clock"))
    args = parser.parse_args()
    scratch = args.scratch.resolve()
    path = scratch / args.variant / "sage_epyc"
    net = hashlib.sha256((path / "weights.npz").read_bytes()).hexdigest()
    assert net == pilot(scratch)["NET"]
    os.environ["SAGE_NUMBA_CACHE"] = "0"
    sys.path.insert(0, str(path))
    with redirect_stdout(sys.stderr):
        import agent
        import zboard
        import zeval
        import zsearch
    api = runpy.run_path(str(scratch / "api_history.py"))
    ep = runpy.run_path(str(scratch / "ep_hash.py"))
    rep = runpy.run_path(str(scratch / "qsearch_repetition.py"))
    tt = runpy.run_path(str(scratch / "tt_draw_context.py"))
    emit(variant=args.variant, weights_sha256=net, source_hashes=engine_hashes(path))
    with redirect_stdout(sys.stderr):
        class RepetitionAdapter:
            # The published API-history fixture predates the null-boundary argument.
            @staticmethod
            def is_repetition(hs, hl, ply, half):
                return zsearch.is_repetition(hs, hl, ply, half,
                                             agent.ENGINE.st[zboard.ST_REP_START])

        def run_existing(name, module, call):
            checks = []
            module["emit"].__globals__["emit"] = lambda **row: checks.append(row)
            failed = call()
            assert not failed, (name, failed)
            return checks

        history = run_existing("api_history", api,
                               lambda: api["regression"](agent, zboard, RepetitionAdapter()))
        ep_checks = run_existing("ep_hash", ep, lambda: ep["test"](zboard, np))
        if args.variant == "combination":
            repetition = run_existing("qsearch_repetition", rep,
                                      lambda: rep["run"](rep["Probe"](agent.ENGINE, zboard, zeval, zsearch)))
        else:
            probe = tt["Probe"](agent.ENGINE, zboard, zeval, zsearch)
            def clock_tests():
                tt["clock_cases"](probe, True)
                tt["synthetic_cases"](probe, True)
                tt["roles"](probe)
                return 0
            repetition = run_existing("qsearch_and_clock", tt, clock_tests)
    for suite, rows in (("api_history", history), ("ep_hash", ep_checks), ("search", repetition)):
        emit(suite=suite, evidence=rows)
    interactive_checks(agent, zboard, zsearch, zeval, api, tt)


if __name__ == "__main__":
    main()

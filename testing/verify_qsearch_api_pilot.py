"""Replay the public-API pilot artifacts and verify pairing, clocks and PGNs."""
import argparse
import collections
import hashlib
import json
from pathlib import Path

import chess
import chess.pgn

from qsearch_api_pilot import NET, OPENINGS, SOURCE, end, loss, reply_move


def verify(directory):
    records = [json.loads(line) for line in (directory / "match.jsonl").read_text(encoding="utf-8").splitlines()]
    data = iter(records)
    setup = next(data)
    assert setup["event"] == "setup" and setup["versions"] == SOURCE and setup["weights_sha256"] == NET
    assert setup["openings_sha256"] == hashlib.sha256(json.dumps(OPENINGS).encode()).hexdigest()
    assert setup["games_planned"] == 4
    totals = collections.Counter()
    imports, calls = [], []
    scores = collections.defaultdict(list)
    with (directory / "match.pgn").open(encoding="utf-8") as pgns:
        for pair, (_, fen) in enumerate(OPENINGS, 1):
            for white in SOURCE:
                black = next(n for n in SOURCE if n != white)
                for colour, engine in (("white", white), ("black", black)):
                    init = next(data)
                    assert (init["event"], init["pair"], init["colour"], init["engine"]) == ("init", pair, colour, engine)
                    assert init["accepted"] and 0 <= init["elapsed_ms"] <= 30000
                    imports.append(init["elapsed_ms"])
                board = chess.Board(fen)
                clocks = {colour: float(setup["initial_ms"]) for colour in chess.COLORS}
                failure = None
                for row in data:
                    if row["event"] == "game":
                        break
                    assert row["event"] == "move" and row["pair"] == pair and row["white"] == white
                    assert end(board, setup["max_ply"]) is None and failure is None
                    side = board.turn
                    assert row["side"] == chess.COLOR_NAMES[side] and row["engine"] == (white if side else black)
                    assert row["ply"] == board.ply() and row["before_ms"] == clocks[side]
                    assert row["request"] == {"fen": board.fen(), "time_left_ms": int(clocks[side])}
                    assert row["elapsed_ms"] >= 0
                    calls.append(row["elapsed_ms"])
                    move, failure = reply_move(board, row["response"], row["elapsed_ms"], clocks[side])
                    if row["failure"] in ("wire_failure", "flag") and not row["response"]:
                        failure = row["failure"]
                    assert row["failure"] == failure
                    clocks[side] -= row["elapsed_ms"]
                    if move is not None:
                        board.push(move)
                        clocks[side] += setup["increment_ms"]
                    assert abs(row["after_ms"] - clocks[side]) < 1e-8
                assert row["event"] == "game" and row["pair"] == pair
                assert row["fen"] == fen and row["white"] == white and row["black"] == black
                assert row["played"] == len(board.move_stack) and row["absolute_ply"] == board.ply()
                expected = (loss(board, board.turn, failure), failure) if failure else end(board, setup["max_ply"])
                assert (row["result"], row["termination"]) == expected
                expected_points = {"1-0": float(white != "baseline"), "0-1": float(white == "baseline"), "1/2-1/2": 0.5}[row["result"]]
                assert row["candidate_score"] == expected_points
                game = chess.pgn.read_game(pgns)
                assert game is not None and not game.errors and game.board().fen() == chess.Board(fen).fen()
                assert game.headers["Result"] == row["result"] and game.headers["Termination"] == row["termination"]
                assert game.headers["White"] == white and game.headers["Black"] == black
                assert list(game.mainline_moves()) == board.move_stack
                totals[row["termination"]] += 1
                scores[pair].append(expected_points)
        assert chess.pgn.read_game(pgns) is None
    assert next(data, None) is None
    print(json.dumps({"games": 4, "starts": len(imports), "calls": len(calls),
                      "startup_min_ms": min(imports), "startup_max_ms": max(imports),
                      "max_call_ms": max(calls), "terminations": totals, "pair_scores": scores}, sort_keys=True))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("directory", type=Path)
    verify(parser.parse_args().directory)

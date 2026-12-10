"""Local smoke match. Keep paired results and raw PGNs; this is not an Elo test."""

import argparse
from contextlib import ExitStack
from pathlib import Path
import subprocess
import sys
import time

import chess
import chess.engine
import chess.pgn

from terminal_scoring import emit, pin_cpu


OPENINGS = (
    "e4 e5 Nf3 Nc6 Bb5 a6",
    "d4 d5 c4 e6 Nc3 Nf6",
    "e4 c5 Nf3 d6 d4 cxd4 Nxd4 Nf6 Nc3",
    "d4 Nf6 c4 g6 Nc3 Bg7 e4 d6",
)


def play(engines, cid, opening, initial, increment, ply_limit):
    game = chess.pgn.Game()
    event = game
    board = game.board()
    for san in opening.split():
        move = board.parse_san(san)
        event = event.add_variation(move)
        board.push(move)
    game.headers.update(Event="Sage local terminal-scoring smoke",
                        White="candidate" if cid else "baseline", Black="baseline" if cid else "candidate")
    clocks = [initial, initial]
    termination = "ply limit"
    winner = None
    for played in range(ply_limit + 1):
        outcome = board.outcome()
        if outcome:
            winner, termination = outcome.winner, outcome.termination.name
            break
        if board.is_repetition(3) or board.is_fifty_moves():
            termination = "threefold or fifty moves (local harness)"
            break
        if played == ply_limit:
            break
        mover = board.turn
        limit = chess.engine.Limit(white_clock=clocks[chess.WHITE], black_clock=clocks[chess.BLACK],
                                   white_inc=increment, black_inc=increment)
        start = time.perf_counter()
        try:
            move = engines[mover].play(board, limit, game=game).move
        except (chess.engine.EngineError, TimeoutError):
            winner, termination = not mover, "engine error"
            break
        clocks[mover] -= time.perf_counter() - start
        if clocks[mover] <= 0:
            winner, termination = not mover, "time forfeit"
            break
        if move not in board.legal_moves:
            winner, termination = not mover, "illegal move"
            break
        clocks[mover] += increment
        event = event.add_variation(move)
        board.push(move)
    game.headers.update(Result="1/2-1/2" if winner is None else "1-0" if winner else "0-1",
                        Termination=termination, PlyCount=str(board.ply()))
    return game, 0.5 if winner is None else int(winner == cid)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--baseline", type=Path, required=True)
    ap.add_argument("--candidate", type=Path, required=True)
    ap.add_argument("--pgn", type=Path, required=True)
    ap.add_argument("--cpu", type=int, default=0)
    ap.add_argument("--initial", type=float, default=3)
    ap.add_argument("--increment", type=float, default=0.1)
    ap.add_argument("--ply-limit", type=int, default=160)
    args = ap.parse_args()
    pin_cpu(args.cpu)
    wrapper = Path(__file__).with_name("sage_py_uci.py").resolve()
    points = []
    with ExitStack() as stack, args.pgn.open("w", encoding="utf-8") as pgn:
        baseline, candidate = [
            stack.enter_context(chess.engine.SimpleEngine.popen_uci(
                [sys.executable, "-B", str(wrapper), str(path.resolve())], timeout=60,
                stderr=subprocess.DEVNULL))
            for path in (args.baseline, args.candidate)
        ]
        for number, opening in enumerate(OPENINGS, 1):
            for cid in (chess.WHITE, chess.BLACK):
                engines = [baseline, candidate] if cid else [candidate, baseline]
                game, score = play(engines, cid, opening, args.initial, args.increment, args.ply_limit)
                pgn.write(str(game) + "\n\n")
                pgn.flush()
                points.append(score)
                emit(pair=number, candidate_colour=chess.COLOR_NAMES[cid], candidate_score=score,
                     plies=int(game.headers["PlyCount"]), termination=game.headers["Termination"])
        for engine in (baseline, candidate):
            engine.quit()
    emit(games=len(points), wins=points.count(1), draws=points.count(0.5), losses=points.count(0),
         initial_seconds=args.initial, increment_seconds=args.increment, ply_limit=args.ply_limit, cpu=args.cpu)


if __name__ == "__main__":
    main()

"""Bounded Sage API match over two colour-swapped opening pairs on Windows."""
import argparse
from contextlib import ExitStack
import hashlib
import io
import json
import os
from pathlib import Path
import queue
import subprocess
import sys
import threading
import time
from zipfile import ZipFile

import chess
import chess.pgn

BASE = "5df4e2f5bfe9abeb8fe37f190eafb56ff0614f38"
CANDIDATE = "20de47766de7f9e70ff6b63b6442323b7eb9e5bd"
NET = "e828d392dd77208ca1d5da81e8dfead9183acd71e94d1537035eb12f53f865e6"
OPENINGS = (
    ("starter-grunfeld", "rnbqk2r/pp2ppbp/6p1/2p5/3PP3/2P1BN2/P4PPP/R2QKB1R b KQkq - 1 8"),
    ("rook-ending", "8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 w - - 4 35"),
)
SOURCE = {"baseline": BASE, "qsearch-repetition": CANDIDATE}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def worker(directory, increment):
    sys.path.insert(0, str(directory.resolve()))
    wire = sys.stdout
    sys.stdout = sys.stderr
    import agent
    import zengine
    # Same short-clock adaptation as the existing UCI adapter. The competition
    # increment already matches the default public API budget.
    budget = zengine.budget
    if increment != 500:
        zengine.budget = lambda remaining, inc=500, ply=0: budget(remaining, increment, ply)
    print(json.dumps({"ready": True, "network": agent.WEIGHTS}), file=wire, flush=True)
    for line in sys.stdin:
        request = json.loads(line)
        try:
            move = agent.get_move(request["fen"], request["time_left_ms"])
            info = agent.ENGINE.last_info
            result = {"move": move, "depth": info.get("depth"), "score_cp": info.get("score_cp"),
                      "nodes": info.get("stats", {}).get("nodes"), "fallback": bool(info.get("fallback")),
                      "tablebase": bool(info.get("tablebase"))}
        except Exception as error:
            result = {"error": type(error).__name__}
        print(json.dumps(result, allow_nan=False), file=wire, flush=True)


class WireFailure(Exception):
    pass


class Agent:
    def __init__(self, directory, increment):
        env = {k: v for k, v in os.environ.items() if not k.startswith("SAGE_")}
        env["SAGE_NUMBA_CACHE"] = "0"
        self.process = subprocess.Popen(
            [sys.executable, "-B", str(Path(__file__).resolve()), "--worker", str(directory), "--increment-ms", str(increment)],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            text=True, encoding="utf-8", env=env,
        )
        self.messages = queue.Queue()

        def read():
            try:
                for line in self.process.stdout:
                    self.messages.put(line)
            finally:
                self.messages.put(None)

        threading.Thread(target=read, daemon=True).start()

    def receive(self, seconds):
        line = self.messages.get(timeout=max(0, seconds))
        if line is None:
            raise WireFailure("worker_eof")
        if len(line.encode("utf-8")) > 4096:
            raise WireFailure("oversize_reply")
        try:
            result = json.loads(line)
        except ValueError as exc:
            raise WireFailure("malformed_json") from exc
        if not isinstance(result, dict):
            raise WireFailure("malformed_reply")
        return result

    def close(self):
        if self.process.stdin and not self.process.stdin.closed:
            try:
                self.process.stdin.close()
            except OSError:
                pass
        try:
            self.process.wait(timeout=2)
        except subprocess.TimeoutExpired:
            self.process.kill()
            self.process.wait()


def export(commit, directory):
    blob = subprocess.check_output(["git", "archive", "--format=zip", commit, "sage_epyc"])
    with ZipFile(io.BytesIO(blob)) as archive:
        for entry in archive.namelist():
            name = Path(entry)
            assert name.parts[0] == "sage_epyc" and not name.is_absolute() and ".." not in name.parts
            if not entry.endswith("/"):
                path = directory / name
                path.parent.mkdir(exist_ok=True, parents=True)
                path.write_bytes(archive.read(entry))
    engine = directory / "sage_epyc"
    assert digest(engine / "weights.npz") == NET
    return engine


def end(board, max_ply):
    result = board.outcome()
    if result is not None:
        return result.result(), result.termination.name.lower()
    if board.is_repetition(3):
        return "1/2-1/2", "threefold_repetition"
    if board.is_fifty_moves():
        return "1/2-1/2", "fifty_moves"
    if board.ply() >= max_ply:
        return "1/2-1/2", "ply_cap" if max_ply == 600 else "local_ply_cap"
    return None


def reply_move(board, payload, spent_ms, before_ms):
    if spent_ms > before_ms:
        return None, "flag"
    if "error" in payload:
        return None, "engine_exception"
    try:
        move = chess.Move.from_uci(payload.get("move"))
    except (ValueError, TypeError, AttributeError):
        return None, "malformed_move"
    if move not in board.legal_moves:
        return None, "illegal_move"
    return move, None


def loss(board, side, reason):
    if reason == "flag" and board.has_insufficient_material(not side):
        return "1/2-1/2"
    return "0-1" if side == chess.WHITE else "1-0"


def self_test():
    for _, fen in OPENINGS:
        assert chess.Board(fen).is_valid()
    first = chess.Board(OPENINGS[0][1])
    assert first.ply() == 15 and first.halfmove_clock == 1 and not first.move_stack
    assert end(first, 15) == ("1/2-1/2", "local_ply_cap") and end(first, 16) is None
    first.fullmove_number = 301
    assert end(first, 600) == ("1/2-1/2", "ply_cap")
    repeated = chess.Board()
    for uci in ("g1f3", "g8f6", "f3g1", "f6g8") * 2:
        repeated.push_uci(uci)
    assert end(repeated, 8) == ("1/2-1/2", "threefold_repetition")
    fifty = chess.Board("7k/8/8/8/8/1Q6/K7/8 w - - 100 51")
    assert end(fifty, 600) == ("1/2-1/2", "fifty_moves")
    mate = chess.Board("7k/6Q1/6K1/8/8/8/8/8 b - - 100 51")
    assert end(mate, 100) == ("1-0", "checkmate")
    assert reply_move(chess.Board(), {"move":"e2e4"}, 50, 50)[1] is None
    assert reply_move(chess.Board(), {"move":"e2e4"}, 50.1, 50)[1] == "flag"
    assert reply_move(chess.Board(), {"move":"a2a5"}, 1, 50)[1] == "illegal_move"
    assert reply_move(chess.Board(), {"move":"x"}, 1, 50)[1] == "malformed_move"
    assert reply_move(chess.Board(), {"error":"RuntimeError"}, 1, 50)[1] == "engine_exception"
    assert loss(fifty, chess.WHITE, "flag") == "1/2-1/2"
    print("Harness preflight passed")


def play(args, paths, pair, names, fen, record):
    board = chess.Board(fen)
    clock = {chess.WHITE: float(args.initial_ms), chess.BLACK: float(args.initial_ms)}
    live = {}
    init = {}
    result = reason = None
    with ExitStack() as resources:
        for side in (chess.WHITE, chess.BLACK):
            started = time.perf_counter()
            a = Agent(paths[names[side]], args.increment_ms)
            resources.callback(a.close)
            live[side] = a
            try:
                ready = a.receive(30 - (time.perf_counter() - started))
                if ready != {"ready": True, "network": NET}:
                    raise WireFailure("init_protocol")
            except (queue.Empty, WireFailure):
                init[side] = False
            delay = (time.perf_counter() - started) * 1000
            if side not in init:
                init[side] = delay <= 30000
            record(event="init", pair=pair, colour=chess.COLOR_NAMES[side], engine=names[side],
                   elapsed_ms=delay, accepted=init[side])
        if not all(init.values()):
            result = "void" if not any(init.values()) else ("1-0" if init[chess.WHITE] else "0-1")
            reason = "init_failure"
        while result is None:
            ended = end(board, args.max_ply)
            if ended:
                result, reason = ended
                break
            side = board.turn
            a = live[side]
            send = {"fen": board.fen(), "time_left_ms": int(clock[side])}
            before = clock[side]
            t0 = time.perf_counter()
            try:
                a.process.stdin.write(json.dumps(send) + "\n")
                a.process.stdin.flush()
                response = a.receive(before / 1000)
                elapsed = (time.perf_counter() - t0) * 1000
                move, reason = reply_move(board, response, elapsed, before)
            except (queue.Empty, WireFailure, OSError) as exc:
                elapsed = (time.perf_counter() - t0) * 1000
                response = {}
                move = None
                reason = "flag" if isinstance(exc, queue.Empty) or elapsed > before else "wire_failure"
            clock[side] -= elapsed
            if move is not None:
                clock[side] += args.increment_ms
            record(event="move", pair=pair, white=names[chess.WHITE], side=chess.COLOR_NAMES[side],
                   engine=names[side], ply=board.ply(), before_ms=before, elapsed_ms=elapsed,
                   after_ms=clock[side], request=send, response=response, failure=reason)
            if move is None:
                result = loss(board, side, reason)
                break
            board.push(move)
    candidate = names[chess.WHITE] == "qsearch-repetition"
    points = {"1-0": float(candidate), "0-1": float(not candidate), "1/2-1/2": 0.5, "void": None}[result]
    row = dict(event="game", pair=pair, white=names[chess.WHITE], black=names[chess.BLACK], candidate_score=points,
               fen=fen, result=result, termination=reason, played=len(board.move_stack), absolute_ply=board.ply())
    record(**row)
    pgn = chess.pgn.Game.from_board(board)
    pgn.headers.update(Event="Sage Windows API pilot", Round=str(pair), White=names[chess.WHITE], Black=names[chess.BLACK],
                       Result=result if result != "void" else "*", Termination=reason)
    return pgn, row


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--worker", type=Path, help=argparse.SUPPRESS)
    parser.add_argument("--self-test", action="store_true")
    parser.add_argument("--scratch", type=Path)
    parser.add_argument("--out", type=Path)
    parser.add_argument("--initial-ms", type=int, default=6000)
    parser.add_argument("--increment-ms", type=int, default=100)
    parser.add_argument("--max-ply", type=int, default=130)
    args = parser.parse_args()
    if args.worker:
        worker(args.worker, args.increment_ms)
        return
    if args.self_test:
        self_test()
        return
    if args.scratch is None or args.out is None:
        parser.error("--scratch and --out are required")
    args.scratch.mkdir(parents=True)
    args.out.mkdir(parents=True)
    paths = {n: export(c, args.scratch / n) for n, c in SOURCE.items()}
    with (args.out / "match.jsonl").open("x", encoding="utf-8", newline="\n") as raw, (
        args.out / "match.pgn"
    ).open("x", encoding="utf-8", newline="\n") as games:
        def record(**row):
            print(json.dumps(row, sort_keys=True), file=raw, flush=True)
        record(event="setup", versions=SOURCE, weights_sha256=NET,
               openings_sha256=hashlib.sha256(json.dumps(OPENINGS).encode()).hexdigest(),
               initial_ms=args.initial_ms, increment_ms=args.increment_ms, max_ply=args.max_ply,
               games_planned=4, platform=sys.platform, python=sys.version.split()[0], chess=chess.__version__)
        for pair, (label, fen) in enumerate(OPENINGS, 1):
            for swap in (False, True):
                names = {chess.WHITE: "qsearch-repetition" if swap else "baseline",
                         chess.BLACK: "baseline" if swap else "qsearch-repetition"}
                pgn, row = play(args, paths, pair, names, fen, record)
                print(pgn, file=games, end="\n\n", flush=True)
                print(label, json.dumps(row), flush=True)


if __name__ == "__main__":
    main()

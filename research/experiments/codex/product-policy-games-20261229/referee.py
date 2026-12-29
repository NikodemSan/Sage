"""Competition-clock FEN API referee adapted from the Sage Windows API pilot."""
import argparse
from contextlib import ExitStack
import hashlib
import json
import os
from pathlib import Path
import queue
import subprocess
import sys
import threading
import time

import chess
import chess.pgn

BASE = "001005a306affdb7a8cb5e812d93733856e4b15e"
OPENINGS = (
    ("starter-grunfeld", "rnbqk2r/pp2ppbp/6p1/2p5/3PP3/2P1BN2/P4PPP/R2QKB1R b KQkq - 1 8"),
    ("rook-ending", "8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 w - - 4 35"),
)
NETWORKS = {arm:cfg["network"] for arm,cfg in json.loads(
    (Path(__file__).resolve().parent/"spec.json").read_bytes())["arms"].items()}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def ready_for(tag):
    manifest=json.loads((Path(__file__).resolve().parent/'pins.json').read_bytes())
    return dict(ready=True,network=NETWORKS[tag],arm=tag,eval=manifest[tag]['zeval.py'])


def worker(directory, increment):
    sys.path.insert(0, str(directory.resolve()))
    wire = sys.stdout
    sys.stdout = sys.stderr
    import agent
    network = agent.WEIGHTS
    import zeval
    import zboard,zsearch
    tag=directory.name
    assert tag in NETWORKS and network==NETWORKS[tag]
    for module in (agent,zboard,zsearch,zeval):
        assert Path(module.__file__).resolve().parent==directory.resolve()
    import zengine,sl_spec
    for module in (zengine,sl_spec):
        assert Path(module.__file__).resolve().parent==directory.resolve()
    here=Path(__file__).resolve().parent
    config=json.loads((here/'spec.json').read_bytes())['arms'][tag]
    assert hasattr(zboard,'ST_OCCUPANCY')==config['occupancy']
    assert hasattr(zboard,'ST_PAWN_KEY')==config['occupancy']
    assert tuple(agent.ENGINE.w1.shape)==tuple(config['shape'])
    assert agent.ENGINE.tt.nbytes==128*1024*1024
    assert zeval.KING_REGION.tolist()==[2*(i//16)+i%8//4 for i in range(64)]
    if 'params' in config:
        assert all(zsearch.PARAMS[k]==val and getattr(zsearch,k)==val for k,val in config['params'].items())
    for fn,h in json.loads((here/'pins.json').read_bytes())[tag].items():
        if fn.endswith('.py'): assert digest(directory/fn)==h
    if tag=='trial':
        import zpolicy,policy_core,geometry
        assert zsearch.guide is zpolicy.guide
        assert all(Path(x.__file__).resolve().parent==directory.resolve() for x in [zpolicy,policy_core,geometry])
        assert digest(directory/'policy.npz')=='4e785a3bbfd0261bc39e36b593e569fb20f509f90790629c4d458f3ad41707ee'
    else:
        assert not hasattr(zsearch,'guide') and not (directory/'policy.npz').exists()
    if True:
        import zpaired
        assert hasattr(zsearch,'WORK_DTYPE')
        assert Path(zpaired.__file__).resolve().parent==directory.resolve() and zpaired.AVX2
        assert agent.ENGINE.w2.dtype.name=='int16' and agent.ENGINE.w2.shape==(8224,)
    else:
        assert agent.ENGINE.w2.dtype.name=='float64' and agent.ENGINE.w2.shape==(8200,)
    assert increment == 500  # Both players already budget for the actual increment.
    print(json.dumps(dict(ready=True,network=network,arm=tag,eval=digest(Path(zeval.__file__)))), file=wire, flush=True)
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
        env = {k: v for k, v in os.environ.items() if not k.upper().startswith(("SAGE_", "NUMBA_"))}
        env["SAGE_NUMBA_CACHE"] = "1"
        env["NUMBA_CACHE_DIR"] = str(directory.resolve() / "__numba_cache__" / os.environ["SAGE_STAGE2_LANE"])
        env.update(dict.fromkeys(("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMBA_NUM_THREADS"), "1"))
        self.process = subprocess.Popen(
            [sys.executable, "-B", str(Path(__file__).resolve()), "--worker", str(directory), "--increment-ms", str(increment)],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=None, cwd=directory,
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
                if ready != ready_for(names[side]):
                    raise WireFailure("init_protocol")
                init_error = None
            except queue.Empty:
                ready, init_error = None, "init_timeout"
            except WireFailure as exc:
                ready, init_error = None, str(exc)
            delay = (time.perf_counter() - started) * 1000
            init[side] = init_error is None and delay <= 30000
            record(event="init", pair=pair, colour=chess.COLOR_NAMES[side], engine=names[side],
                   elapsed_ms=delay, accepted=init[side], ready=ready, error=init_error)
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
    sage_white = names[chess.WHITE] == "trial"
    points = {"1-0": float(sage_white), "0-1": float(not sage_white), "1/2-1/2": 0.5, "void": None}[result]
    row = dict(event="game", pair=pair, white=names[chess.WHITE], black=names[chess.BLACK], sage_score=points,
               fen=fen, result=result, termination=reason, played=len(board.move_stack), absolute_ply=board.ply())
    record(**row)
    pgn = chess.pgn.Game.from_board(board)
    pgn.headers.update(Event='Sage quiet policy d6 vs compact Packed T13', TimeControl='120+0.5', Round=str(pair), White=names[chess.WHITE], Black=names[chess.BLACK],
                       Result=result if result != "void" else "*", Termination=reason)
    return pgn, row


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--worker", type=Path)
    parser.add_argument("--increment-ms", type=int, default=500)
    args = parser.parse_args()
    if args.worker:
        worker(args.worker, args.increment_ms)
    else:
        self_test()

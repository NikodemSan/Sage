"""Frozen paired-colour trial of combined Net 4 against the original pin."""
import argparse
from collections import Counter, defaultdict
from contextlib import ExitStack
import ctypes
import hashlib
import io
import json
import math
import os
from pathlib import Path
import random
import shutil
import statistics
import subprocess
import sys
import time
from zipfile import ZipFile

import chess
import chess.pgn
import numba
import numpy

from openings import LINES
import referee

ROOT = Path(__file__).resolve().parent
REPO = ROOT.parent.parent / "Sage"
PRIOR = ROOT.parent / "net4-pawn-key-v9-120p05"
OCCUPANCY = ROOT.parent / "net4-movegen-occupancy"
ARMS = ("pin", "combined")
CPUS = (0, 2, 4, 6, 8, 10)
TC = {"initial_ms": 120000, "increment_ms": 500, "max_ply": 600}
IMPORT_MS = 30000
CHANGED = ("zboard.py", "zsearch.py")
HARNESS = ("runner.py", "referee.py", "openings.py", "pawn-key.patch", "occupancy.patch")


def json_file(path, value):
    with path.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(value, stream, indent=2, sort_keys=True)
        stream.write("\n")


def read_json(path):
    return json.loads(path.read_bytes())


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def pin(cpu):
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.SetProcessAffinityMask.argtypes = (ctypes.c_void_p, ctypes.c_size_t)
    if not kernel.SetProcessAffinityMask(ctypes.c_void_p(-1), 1 << cpu):
        raise ctypes.WinError(ctypes.get_last_error())


def build_paths(scratch):
    return {arm: scratch / arm for arm in ARMS}


def versions():
    return {"python": sys.version, "numpy": numpy.__version__, "numba": numba.__version__,
            "chess": chess.__version__, "platform": sys.platform}


def manifest(directory, paths):
    return {name: sha(directory / name) for name in sorted(paths)}


def freeze(scratch, out):
    paths = build_paths(scratch)
    original = subprocess.check_output(
        ["git", "-C", str(REPO), "archive", "--format=zip", referee.BASE, "sage_epyc"]
    )
    with ZipFile(io.BytesIO(original)) as archive:
        sources = []
        for entry in archive.namelist():
            source = Path(entry)
            assert source.parts[0] == "sage_epyc" and not source.is_absolute() and ".." not in source.parts
            if entry.endswith("/"):
                continue
            relative = source.relative_to("sage_epyc")
            target = paths["pin"] / relative
            target.parent.mkdir(exist_ok=True, parents=True)
            content = archive.read(entry)
            if target.exists():
                assert target.read_bytes() == content
            else:
                with target.open("xb") as payload:
                    payload.write(content)
            sources.append(relative.as_posix())
    shutil.copytree(paths["pin"], paths["combined"])
    for name in CHANGED:
        shutil.copyfile(OCCUPANCY / "engines" / "candidate" / name, paths["combined"] / name)
    fingerprints = {name: manifest(path, sources) for name, path in paths.items()}
    previous = read_json(PRIOR / "evidence" / "plan.json")
    tested = read_json(OCCUPANCY / "plan.json")
    assert previous["files"]["pin"] == fingerprints["pin"]
    assert tested["source"] == referee.BASE and tested["weights_sha256"] == referee.NET
    assert all(fingerprints["combined"][name] == expected
               for name, expected in tested["engines"]["candidate"].items())
    assert sorted(name for name in sources
                  if fingerprints["pin"][name] != fingerprints["combined"][name]) == list(CHANGED)

    previous_positions = {
        tuple(game["fen"].split()[:4])
        for schedule in previous["schedule"].values() for game in schedule
    }
    schedules = {str(cpu): [] for cpu in CPUS}
    positions = set()
    assert len(LINES) == 36 and len(dict(LINES)) == 36
    for index, (opening, line) in enumerate(LINES):
        board = chess.Board()
        for san in line.split():
            board.push_san(san)
        assert board.is_valid() and board.ply() == 16
        assert board.outcome(claim_draw=True) is None
        key = tuple(board.fen().split()[:4])
        assert key not in positions and key not in previous_positions
        positions.add(key)
        lane = index % len(CPUS)
        block = index // len(CPUS)
        combined_first_white = (lane + block) % 2 == 0
        for offset, combined_white in enumerate((combined_first_white, not combined_first_white)):
            white, black = ("combined", "pin") if combined_white else ("pin", "combined")
            schedules[str(CPUS[lane])].append({
                "round": index * 2 + offset + 1, "opening": opening, "san": line,
                "fen": board.fen(), "arm": "combined", "white": white, "black": black,
            })
    for schedule in schedules.values():
        assert len(schedule) == 12
        assert len({(game["fen"], game["white"]) for game in schedule}) == 12
        assert Counter(game["white"] for game in schedule[::2]) == {"pin": 3, "combined": 3}
        for first, second in zip(schedule[::2], schedule[1::2]):
            assert first["fen"] == second["fen"] and first["white"] == second["black"]

    out.mkdir()
    json_file(out / "plan.json", {
        "question": "Does Net 4 with the pawn-key and occupancy changes beat the original pin at 120+0.5?",
        "source": {
            "sage_epyc": referee.BASE,
            "pawn_key_patch_sha256": sha(ROOT / "pawn-key.patch"),
            "occupancy_patch_sha256": sha(ROOT / "occupancy.patch"),
            "exact_occupancy_probe_plan_sha256": sha(OCCUPANCY / "plan.json"),
            "previous_match_plan_sha256": sha(PRIOR / "evidence" / "plan.json"),
        },
        "weights": referee.NETWORKS, "files": fingerprints,
        "harness": {name: sha(ROOT / name) for name in HARNESS},
        "timing": TC, "import_limit_ms": IMPORT_MS, "lanes": CPUS, "threads": 1, "tt_mib_per_engine": 128,
        "machine": "Local Windows, Ryzen 5 5600XT, 16 GB. Six separate physical cores.",
        "dependencies": versions(), "openings_count": len(LINES), "games_planned": len(LINES) * 2,
        "opening_selection": "36 original frozen 16-ply variations, checked against prior local game starting "
                             "positions. Both colours per opening on the same core. Colour order alternates.",
        "schedule": schedules,
        "stop": "Fixed 72 games, with no result-based early stop. A verified harness or infrastructure "
                "fault invalidates affected results.",
        "report": "Paired opening scores, WDL, all terminations/failures, and 20,000 fixed-seed "
                  "bootstrap resamples of opening pairs for the candidate score interval.",
        "advance": {"minimum_score": 0.52, "lower_95_bound_strictly_above": 0.5},
        "decision": "A passing local screen warrants an independent opponent-facing confirmation. "
                    "Shared baseline promotion is a separate decision.",
        "referee": "Public FEN-plus-time API. No evaluation adjudication. Threefold, 50-move, 600 absolute plies. "
                   "Fresh workers each game, one thread per worker, no disk JIT cache.",
    })


def validate(scratch, out):
    plan = read_json(out / "plan.json")
    assert plan["harness"] == {name: sha(ROOT / name) for name in HARNESS}
    assert plan["dependencies"] == versions()
    paths = build_paths(scratch)
    assert all(manifest(paths[name], entries) == entries for name, entries in plan["files"].items())
    return plan, paths


def smoke(scratch, out, cpu):
    pin(cpu)
    plan, paths = validate(scratch, out)
    order = ARMS if plan["lanes"].index(cpu) % 2 else ARMS[::-1]
    fen = plan["schedule"][str(cpu)][0]["fen"]
    replies = []
    imports = {}
    with ExitStack() as cleanup:
        active = {}
        for name in order:
            start = time.perf_counter()
            agent = referee.Agent(paths[name], TC["increment_ms"])
            cleanup.callback(agent.close)
            ready = agent.receive(IMPORT_MS / 1000 - (time.perf_counter() - start))
            elapsed = (time.perf_counter() - start) * 1000
            assert ready == {"ready": True, "network": referee.NETWORKS[name]}
            assert elapsed <= IMPORT_MS
            imports[name] = elapsed
            active[name] = agent
            print(f"{cpu} {name} imported in {elapsed:.1f} ms", flush=True)
        for name, agent in active.items():
            budget = 1500
            agent.process.stdin.write(json.dumps({"fen": fen, "time_left_ms": budget}) + "\n")
            agent.process.stdin.flush()
            response = agent.receive(4)
            move, error = referee.reply_move(chess.Board(fen), response, 0, budget)
            assert error is None and move is not None and not response.get("fallback"), response
            replies.append({"engine": name, "reply": response})
    json_file(out / f"preflight-cpu{cpu}.json", {"cpu": cpu, "imports_ms": imports, "fen": fen, "replies": replies})


def run(scratch, out, cpu):
    pin(cpu)
    plan, paths = validate(scratch, out)
    lane = out / f"cpu{cpu}"
    lane.mkdir()
    with (lane / "match.jsonl").open("x", encoding="utf-8", newline="\n") as raw, (
        lane / "match.pgn"
    ).open("x", encoding="utf-8", newline="\n") as games:
        def record(**row):
            print(json.dumps(row, sort_keys=True, allow_nan=False), file=raw, flush=True)

        record(event="setup", cpu=cpu, plan_sha256=sha(out / "plan.json"), timing=plan["timing"],
               dependencies=versions(), pid=os.getpid())
        for game in plan["schedule"][str(cpu)]:
            names = {chess.WHITE: game["white"], chess.BLACK: game["black"]}
            print(f"Starting round {game['round']} {game['opening']} {game['white']} {game['black']}", flush=True)
            pgn, row = referee.play(argparse.Namespace(**plan["timing"]), paths, game["round"], names, game["fen"], record)
            pgn.headers["Opening"] = game["opening"]
            print(pgn, file=games, end="\n\n", flush=True)
            print(json.dumps(row, sort_keys=True), flush=True)


def points(result, sage_white):
    return {"1-0": float(sage_white), "0-1": float(not sage_white), "1/2-1/2": 0.5, "void": None}[result]


def read_moves(rows, game, setup, accepted, metrics):
    clocks = dict.fromkeys(chess.COLORS, float(setup["timing"]["initial_ms"]))
    board = chess.Board(game["fen"])
    failure = None
    row = next(rows)
    while row["event"] == "move":
        assert all(accepted.values()) and failure is None and referee.end(board, setup["timing"]["max_ply"]) is None
        side = chess.COLOR_NAMES[board.turn]
        assert (row["pair"], row["white"], row["ply"], row["side"], row["engine"]) == (
            game["round"], game["white"], board.ply(), side, game[side])
        before = clocks[board.turn]
        assert row["before_ms"] == before and row["elapsed_ms"] >= 0
        assert row["request"] == {"fen": board.fen(), "time_left_ms": int(before)}
        response = row["response"]
        move, failure = referee.reply_move(board, response, row["elapsed_ms"], before)
        if not response and row["failure"] in ("flag", "wire_failure"):
            move, failure = None, row["failure"]
        assert row["failure"] == failure
        after = before - row["elapsed_ms"]
        metric = metrics[row["engine"]]
        metric["calls"] += 1
        metric["max_call_ms"] = max(metric["max_call_ms"], row["elapsed_ms"])
        if failure:
            metric[failure] += 1
        if move is not None:
            metric["fallbacks"] += bool(response.get("fallback"))
            metric["tablebase_hits"] += bool(response.get("tablebase"))
            after += setup["timing"]["increment_ms"]
        clocks[board.turn] = after
        assert math.isclose(after, row["after_ms"], abs_tol=1e-8)
        if move is not None:
            board.push(move)
        row = next(rows)
    return board, row, failure


def verify(scratch, out, cpu):
    pin(cpu)
    plan, _ = validate(scratch, out)
    lane = out / f"cpu{cpu}"
    metrics = defaultdict(Counter)
    outcomes = []
    with (lane / "match.jsonl").open(encoding="utf-8") as raw, (lane / "match.pgn").open(encoding="utf-8") as pgns:
        rows = map(json.loads, raw)
        setup = next(rows)
        assert (setup["event"], setup["cpu"], setup["plan_sha256"], setup["timing"], setup["dependencies"]) == (
            "setup", cpu, sha(out / "plan.json"), plan["timing"], plan["dependencies"])
        for game in plan["schedule"][str(cpu)]:
            accepted = {}
            for side in (chess.WHITE, chess.BLACK):
                color = chess.COLOR_NAMES[side]
                engine = game[color]
                row = next(rows)
                assert (row["event"], row["pair"], row["colour"], row["engine"]) == ("init", game["round"], color, engine)
                assert row["elapsed_ms"] >= 0
                ready = row["ready"] == {"ready": True, "network": plan["weights"][engine]}
                accepted[side] = ready and row["error"] is None and row["elapsed_ms"] <= plan["import_limit_ms"]
                assert row["accepted"] == accepted[side]
                metrics[engine]["init_failures"] += not accepted[side]
                metrics[engine]["imports"] += 1
                metrics[engine]["init_max_ms"] = max(metrics[engine]["init_max_ms"], row["elapsed_ms"])
            board, row, failure = read_moves(rows, game, setup, accepted, metrics)
            assert (row["event"], row["pair"], row["fen"], row["white"], row["black"]) == (
                "game", game["round"], game["fen"], game["white"], game["black"])
            assert (row["played"], row["absolute_ply"]) == (len(board.move_stack), board.ply())
            if not all(accepted.values()):
                result = "void" if not any(accepted.values()) else ("1-0" if accepted[chess.WHITE] else "0-1")
                expected = result, "init_failure"
            elif failure:
                expected = referee.loss(board, board.turn, failure), failure
            else:
                expected = referee.end(board, setup["timing"]["max_ply"])
            assert (row["result"], row["termination"]) == expected
            score = points(row["result"], game["white"] == game["arm"])
            assert row["sage_score"] == score
            pgn = chess.pgn.read_game(pgns)
            assert pgn and not pgn.errors and pgn.board().fen() == chess.Board(game["fen"]).fen()
            assert (pgn.headers["Round"], pgn.headers["White"], pgn.headers["Black"], pgn.headers["Opening"]) == (
                str(game["round"]), game["white"], game["black"], game["opening"])
            assert pgn.headers["Termination"] == row["termination"]
            assert pgn.headers["Result"] == ("*" if row["result"] == "void" else row["result"])
            assert list(pgn.mainline_moves()) == board.move_stack
            outcomes.append({**game, "score": score, "result": row["result"], "termination": row["termination"]})
        assert next(rows, None) is None and chess.pgn.read_game(pgns) is None
    print(json.dumps({"cpu": cpu, "games": outcomes, "metrics": metrics,
                      "hashes": {name: sha(lane / name) for name in ("match.jsonl", "match.pgn")}}, sort_keys=True))


def elo(score):
    return 400 * math.log10(score / (1 - score)) if 0 < score < 1 else None


def summary(out):
    plan = read_json(out / "plan.json")
    lanes = [read_json(out / f"cpu{cpu}" / "verification.json") for cpu in plan["lanes"]]
    blocks = defaultdict(list)
    wdl = Counter()
    terms = Counter()
    for lane in lanes:
        expected = plan["schedule"][str(lane["cpu"])]
        assert len(lane["games"]) == len(expected)
        for game, schedule in zip(lane["games"], expected):
            assert all(game[k] == v for k, v in schedule.items())
            score = game["score"]
            wdl[{None: "void", 0: "loss", .5: "draw", 1: "win"}[score]] += 1
            terms[game["termination"]] += 1
            blocks[game["opening"]].append(score)
    assert len(blocks) == plan["openings_count"] and all(len(block) == 2 for block in blocks.values())
    usable = not (terms["init_failure"] or terms["wire_failure"])
    games = sum(wdl.values())
    assert games == plan["games_planned"]
    result = dict(games=games, plan_sha256=sha(out / "plan.json"), usable_as_strength_screen=usable,
                  combined_wdl=wdl, terminations=terms, paired_opening_scores=blocks,
                  lanes=[{key: value for key, value in lane.items() if key != "games"} for lane in lanes])
    if usable:
        means = [statistics.mean(block) for block in blocks.values()]
        score = statistics.mean(means)
        rng = random.Random(12122026)
        limits = sorted(statistics.mean(rng.choices(means, k=len(means))) for _ in range(20_000))
        result.update(combined_score=score, descriptive_head_to_head_elo=elo(score),
                      bootstrap_95_score_interval=[limits[500], limits[19499]],
                      advances_to_external_opponent_screen=(
                          score >= plan["advance"]["minimum_score"]
                          and limits[500] > plan["advance"]["lower_95_bound_strictly_above"]
                          and not any(terms[reason] for reason in
                                      ("engine_exception", "malformed_move", "illegal_move"))))
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=("freeze", "smoke", "run", "verify", "summary"))
    parser.add_argument("path", type=Path)
    parser.add_argument("out", type=Path, nargs="?")
    parser.add_argument("cpu", type=int, nargs="?")
    args = parser.parse_args()
    if args.mode == "summary":
        summary(args.path)
    elif args.mode == "freeze":
        freeze(args.path, args.out)
    else:
        {"smoke": smoke, "run": run, "verify": verify}[args.mode](args.path, args.out, args.cpu)


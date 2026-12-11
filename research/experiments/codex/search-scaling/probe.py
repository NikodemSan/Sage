"""Compare two Sage nets and two depths, then grade the moves with Stockfish."""

import argparse
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
import csv
import hashlib
import io
import json
import os
from pathlib import Path
import random
import shutil
import subprocess
import sys
from zipfile import ZipFile


SOURCE = "5df4e2f5bfe9abeb8fe37f190eafb56ff0614f38"
NET5_SOURCE = "1718bd3e7233e1e9eb5f25dffdef54ca2924baf1"
NET4 = "e828d392dd77208ca1d5da81e8dfead9183acd71e94d1537035eb12f53f865e6"
STOCKFISH = "c86215fa1977d53b82ed854540a4c7b025be4cd042276c85ba3de53fb9118911"
CPUS = (0, 2, 4, 6, 8, 10)
NETS = ("net4", "net5a")
SEED = 512018
DEPTHS = (12, 18)
ORACLE_DEPTHS = (20, 22)


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def rows(path):
    with path.open(newline="", encoding="utf-8") as stream:
        return list(csv.DictReader(stream))


def write(path, value):
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n")


def read(path):
    return json.loads(path.read_bytes())


def build_cases():
    import chess

    analysis = Path("analysis")
    games = {int(row["idx"]): float(row["sage_score"]) for row in rows(analysis / "games_summary.csv")
             if row["tag"] == "sf_v4_ft"}
    cases = []
    for row in rows(analysis / "mistakes.csv"):
        if not (row["tag"] == "sf_v4_ft" and row["kind"] == "decisive" and row["phase"] == "middlegame"
                and -100 < int(row["pre_cp"]) <= 250 and int(row["loss"]) >= 100):
            continue
        quiet = row["type"] == "positional:eval_drift"
        if quiet or row["type"].startswith("tactical:"):
            cases.append(dict(group="quiet_loss" if quiet else "tactical_loss", game=int(row["idx"]),
                              fen=row["fen"], played=row["uci"], older_best=row["sf_best"],
                              older_loss=int(row["loss"]), older_pre_cp=int(row["pre_cp"]), older_type=row["type"]))

    eligible = defaultdict(list)
    for row in rows(analysis / "sage_replay_scores.csv"):
        if row["tag"] != "sf_v4_ft" or row["mode"] != "sample" or not row["sf_after"]:
            continue
        # analysis/scripts/mkjobs.py offsets the replay sample IDs.
        game = int(row["idx"]) - 100000
        if games[game] < 0.5 or abs(int(row["sf_after"])) > 50 or int(row["i"]) < 20:
            continue
        board = chess.Board(row["fen"])
        if len(board.pieces(chess.QUEEN, chess.WHITE)) != 1 or len(board.pieces(chess.QUEEN, chess.BLACK)) != 1:
            continue
        if sum(len(board.pieces(t, side)) * weight for t, weight in ((2, 3), (3, 3), (4, 5), (5, 9))
               for side in (chess.WHITE, chess.BLACK)) <= 13:
            continue
        eligible[board.turn].append(row)
    rng = random.Random(SEED)
    selected_games = {case["game"] for case in cases}
    for side in (chess.WHITE, chess.BLACK):
        rng.shuffle(eligible[side])
        selected = 0
        for row in eligible[side]:
            game = int(row["idx"]) - 100000
            if game in selected_games:
                continue
            board = chess.Board(row["fen"])
            if board.legal_moves.count() < 2:
                continue
            cases.append(dict(group="control", game=game, fen=row["fen"], played=row["played"],
                              older_replay_move=row["sage_move"], older_replay_after=int(row["sf_after"])))
            selected_games.add(game)
            selected += 1
            if selected == 5:
                break
        assert selected == 5
    assert len(cases) == 31 and len(selected_games) == len(cases)
    for case in cases:
        board = chess.Board(case["fen"])
        assert board.is_valid() and board.legal_moves.count() > 1
        for move in (case["played"], case.get("older_best", case["played"])):
            assert chess.Move.from_uci(move) in board.legal_moves
    return cases


def prepare(scratch, output, stockfish):
    scratch.mkdir()
    output.mkdir()
    assert digest(stockfish) == STOCKFISH
    blob = subprocess.check_output(["git", "archive", "--format=zip", SOURCE, "sage_epyc"])
    with ZipFile(io.BytesIO(blob)) as archive:
        for name in archive.namelist():
            path = Path(name)
            if path.suffix in (".py", ".npz") and len(path.parts) == 2 and path.parts[0] == "sage_epyc":
                directory = scratch / "net4"
                directory.mkdir(exist_ok=True)
                (directory / path.name).write_bytes(archive.read(name))
    assert digest(scratch / "net4/weights.npz") == NET4
    shutil.copytree(scratch / "net4", scratch / "net5a")
    net5 = scratch / "net5a/weights.npz"
    net5.write_bytes(subprocess.check_output(["git", "show", f"{NET5_SOURCE}:training/nets/sf_v5_h512_ft.npz"]))
    assert digest(net5).startswith("cbc633d83d9c128c")
    cases_path = output / "cases.json"
    write(cases_path, build_cases())
    write(output / "plan.json", dict(
        engine_source=SOURCE, net5_source=NET5_SOURCE, stockfish_sha256=STOCKFISH,
        cases_sha256=digest(cases_path), core_cpus=CPUS, seed=SEED, sage_depths=DEPTHS,
        stockfish_depths=ORACLE_DEPTHS, stockfish_threads=1, stockfish_hash_mib=64,
        sage_timeout_ms=60000,
        evidence_threshold_cp=30, large_error_cp=100,
        corpus={name: digest(Path("analysis") / name) for name in
                ("mistakes.csv", "sage_replay_scores.csv", "games_summary.csv")},
        engines={net: {p.name: digest(p) for p in sorted((scratch / net).iterdir())} for net in NETS}))


def pin(cpu):
    if sys.platform == "win32":
        from ctypes import c_size_t, c_void_p, windll

        if not windll.kernel32.SetProcessAffinityMask(c_void_p(-1), c_size_t(1 << cpu)):
            raise OSError(f"Could not pin logical CPU {cpu}")
    else:
        os.sched_setaffinity(0, {cpu})


def sage_worker(scratch, target, net, cpu, indices):
    pin(cpu)
    for key in tuple(os.environ):
        if key.upper().startswith("SAGE_"):
            del os.environ[key]
    for key in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "NUMBA_NUM_THREADS"):
        os.environ[key] = "1"
    os.environ["SAGE_NUMBA_CACHE"] = "0"
    plan = read(target / "plan.json")
    cases = read(target / "cases.json")
    directory = scratch / net
    for name, sha256 in plan["engines"][net].items():
        assert digest(directory / name) == sha256
    sys.path.insert(0, str(directory))
    from agent import ENGINE as engine
    import chess
    import llvmlite
    import numba
    import numpy
    import platform
    import zsearch

    result = []
    for index in indices:
        fen = cases[index]["fen"]
        engine.new_game()
        engine.sinfo[:] = 0
        engine.last_move = 0
        _, score, reached = engine.search(fen, *([plan["sage_timeout_ms"]] * 2), max_depth=max(DEPTHS), allow_rescue=False)
        assert not engine.last_info["stats"]["stop"] and not engine.last_info["fallback"]
        assert reached == max(DEPTHS) or abs(score) > zsearch.MATE_BOUND
        iterations = [{key: value for key, value in it.items() if key != "ms"}
                      for it in engine.last_info["iterations"]]
        for it in iterations:
            assert chess.Move.from_uci(it["move"]) in chess.Board(fen).legal_moves
        result.append(dict(case=index, iterations=iterations, mate_stop=reached < max(DEPTHS)))
    write(target / f"{net}-cpu{cpu}.json", dict(
        cpu=cpu, net=net, rows=result, plan_sha256=digest(target / "plan.json"),
        versions=dict(python=platform.python_version(), platform=platform.system(), chess=chess.__version__,
                      numpy=numpy.__version__, numba=numba.__version__, llvmlite=llvmlite.__version__)))


def sage_choice(row, depth):
    for iteration in row["iterations"]:
        if iteration["depth"] == depth:
            return iteration
    assert row["mate_stop"] and row["iterations"][-1]["depth"] < depth
    return row["iterations"][-1]


def choices(target):
    results = {}
    for net in NETS:
        entries = [entry for file in sorted(target.glob(f"{net}-cpu*.json"))
                   for entry in read(file)["rows"]]
        assert len(entries) == len(read(target / "cases.json"))
        results[net] = {entry["case"]: entry for entry in entries}
        assert set(results[net]) == set(range(len(entries)))
    return results


def score_with_stockfish(stockfish, target, cpu, indices, *, extra_moves=(), output_name=None):
    pin(cpu)
    import chess
    import chess.engine

    assert digest(stockfish) == STOCKFISH
    plan = read(target / "plan.json")
    cases = read(target / "cases.json")
    sage = choices(target)
    output = []
    with chess.engine.SimpleEngine.popen_uci(str(stockfish), timeout=120, cwd=stockfish.parent) as engine:
        engine.configure({"Threads": plan["stockfish_threads"], "Hash": plan["stockfish_hash_mib"]})

        def record(board, info):
            pv = info["pv"]
            assert pv[0] in board.legal_moves and not (info.get("lowerbound") or info.get("upperbound"))
            score = info["score"].pov(board.turn)
            return dict(pv=[move.uci() for move in pv], cp=score.score(mate_score=10000), mate=score.mate(),
                        depth=info["depth"], nodes=info["nodes"])

        for index in indices:
            case = cases[index]
            board = chess.Board(case["fen"])
            candidate_moves = {case["played"], case.get("older_best", case["played"])}
            candidate_moves.update(sage_choice(sage[net][index], depth)["move"] for net in NETS for depth in DEPTHS)
            candidate_moves.update(extra_moves)
            engine.configure({"Clear Hash": None})
            root = record(board, engine.analyse(board, chess.engine.Limit(depth=max(ORACLE_DEPTHS))))
            candidate_moves.add(root["pv"][0])
            restricted = [chess.Move.from_uci(move) for move in sorted(candidate_moves)]
            by_depth = {}
            for depth in ORACLE_DEPTHS:
                engine.configure({"Clear Hash": None})
                results = [record(board, info) for info in engine.analyse(
                    board, chess.engine.Limit(depth=depth), multipv=len(restricted), root_moves=restricted)]
                assert {row["pv"][0] for row in results} == candidate_moves
                by_depth[depth] = results
            output.append(dict(case=index, root=root, candidates=by_depth))
        write(target / (output_name or f"oracle-cpu{cpu}.json"), dict(
            cpu=cpu, id=engine.id, rows=output, plan_sha256=digest(target / "plan.json")))


def run(scratch, target, stockfish):
    cases = target / "cases.json"
    plan = read(target / "plan.json")
    assert digest(cases) == plan["cases_sha256"]
    indices = range(len(read(cases)))
    with ProcessPoolExecutor(max_workers=len(CPUS)) as pool:
        jobs = [pool.submit(sage_worker, scratch, target, net, cpu, indices[task % 3::3])
                for task, (net, cpu) in enumerate(zip(("net4",) * 3 + ("net5a",) * 3, CPUS, strict=True))]
        for job in jobs:
            job.result()
    print("Sage searches complete", flush=True)
    with ProcessPoolExecutor(max_workers=len(CPUS)) as pool:
        jobs = [pool.submit(score_with_stockfish, stockfish, target, cpu, indices[task::len(CPUS)])
                for task, cpu in enumerate(CPUS)]
        for job in jobs:
            job.result()
    print("Stockfish scoring complete", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=("prepare", "run"))
    parser.add_argument("scratch", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("stockfish", type=Path)
    args = parser.parse_args()
    commands = {"prepare": prepare, "run": run}
    commands[args.mode](args.scratch.resolve(), args.output.resolve(), args.stockfish.resolve())

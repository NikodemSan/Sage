"""Reproduce a held-out, fixed-time Sage screen with independent Stockfish grading."""

import argparse
from collections import Counter, defaultdict
import csv
import ctypes
import difflib
import hashlib
import io
import itertools
import json
import os
from pathlib import Path
import platform
import random
import shutil
import subprocess
import sys
import time
from zipfile import ZipFile


PIN = "5df4e2f5bfe9abeb8fe37f190eafb56ff0614f38"
NET = "e828d392dd77208ca1d5da81e8dfead9183acd71e94d1537035eb12f53f865e6"
SF = "c86215fa1977d53b82ed854540a4c7b025be4cd042276c85ba3de53fb9118911"
CPUS = (0, 2, 4, 6, 8, 10)
SEED = 121126
HARD_MS = 1500
PROBE_DEPTH = 14
ORACLE_DEPTHS = (20, 22)
ARMS = ("pin", "candidate")
ROOT = Path(__file__).resolve().parent


def write(name, data):
    path = ROOT / name
    staging = path.with_suffix(path.suffix + ".tmp")
    staging.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    staging.replace(path)


def read(name):
    return json.loads((ROOT / name).read_bytes())


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def rows(path):
    with path.open(newline="", encoding="utf-8") as stream:
        return list(csv.DictReader(stream))


def reconnect(records, target_fen):
    import chess

    target_fen = chess.Board(target_fen).fen()
    prefix = []
    next_board = None
    for record in sorted(records, key=lambda r: int(r["i"])):
        board = chess.Board(record["fen"])
        if next_board is not None:
            matches = []
            for reply in next_board.legal_moves:
                after = next_board.copy(stack=False)
                after.push(reply)
                if after.fen() == board.fen():
                    matches.append(after)
            if len(matches) != 1:
                prefix = []
        if board.fen() == target_fen:
            return prefix
        board.push_uci(record["played"])
        prefix.extend([record["fen"], board.fen()])
        next_board = board
    return []


def build_cases(repo, old_cases, control_pgndirs):
    import chess
    import chess.pgn

    rng = random.Random(SEED)
    earlier = json.loads(old_cases.read_bytes())
    prior_boards = {row["fen"].split()[0] for row in earlier}
    prior_games = {row["game"] for row in earlier}
    sample = defaultdict(list)
    for row in rows(repo / "analysis/sage_replay_scores.csv"):
        if row["tag"] == "sf_v4_ft" and row["mode"] == "sample":
            sample[int(row["idx"]) - 100000].append(row)
    losses = defaultdict(list)
    seen = set()
    for row in rows(repo / "analysis/mistakes.csv"):
        game = int(row["idx"])
        if (row["tag"] != "sf_v4_ft" or row["who"] != "sage" or row["kind"] != "decisive"
                or int(row["pre_cp"]) <= -100 or game in prior_games or row["fen"].split()[0] in prior_boards):
            continue
        assert game not in seen
        seen.add(game)
        board = chess.Board(row["fen"])
        if board.legal_moves.count() < 2 or board.is_game_over():
            continue
        prefix = reconnect(sample[game], row["fen"])
        losses[row["phase"]].append(dict(
            group="loss", game=f"azure-net4-{game}", fen=row["fen"], played=row["uci"],
            phase=row["phase"], old_clock_s=float(row["clock"]), old_sf_best=row["sf_best"],
            old_sf_loss=int(row["loss"]), prefix=prefix))
    selected = []
    for phase, quota in (("opening", 3), ("middlegame", 4), ("endgame", 5)):
        group = sorted(losses[phase], key=lambda r: r["game"])
        rng.shuffle(group)
        group.sort(key=lambda r: bool(r["prefix"]), reverse=True)
        assert len(group) >= quota
        selected.extend(group[:quota])

    candidates = defaultdict(list)
    for path in control_pgndirs:
        with path.open(encoding="utf-8-sig") as stream:
            for number in itertools.count(1):
                game = chess.pgn.read_game(stream)
                if game is None:
                    break
                assert not game.errors
                side = game.headers["White"] == "baseline"
                assert game.headers["White" if side else "Black"] == "baseline"
                if game.headers["Result"] not in ("1/2-1/2", "1-0" if side else "0-1"):
                    continue
                root = game.board()
                board = root.copy(stack=False)
                prefix = []
                eligible = []
                for move in game.mainline_moves():
                    if (board.turn == side and 22 <= board.fullmove_number <= 40
                            and len(prefix) >= 16 and board.legal_moves.count() >= 2
                            and not board.is_game_over() and not board.is_check()
                            and chess.popcount(board.occupied) >= 12
                            and board.board_fen() not in prior_boards):
                        eligible.append(dict(
                            group="control", fen=board.fen(), played=move.uci(), prefix=prefix.copy(),
                            game=f"{path.parent.name}-pgn-{number}", opening=root.fen(),
                            result=game.headers["Result"]))
                    prefix.append(board.fen())
                    board.push(move)
                if eligible:
                    candidates[side].append(rng.choice(eligible))

    used_openings = set()
    for side in chess.COLORS:
        rng.shuffle(candidates[side])
        added = 0
        for row in candidates[side]:
            if row["opening"] in used_openings:
                continue
            selected.append(row)
            used_openings.add(row["opening"])
            added += 1
            if added == 6:
                break
        assert added == 6, (side, added)
    assert len({r["game"] for r in selected}) == len(selected) == 24
    assert len({chess.Board(r["fen"]).board_fen() for r in selected}) == len(selected)
    for case in selected:
        board = chess.Board(case["fen"])
        assert board.is_valid() and chess.Move.from_uci(case["played"]) in board.legal_moves
    left, right = selected[:12], selected[12:]
    rng.shuffle(left)
    rng.shuffle(right)
    return [r for index in range(6) for r in (*left[2*index:2*index+2], *right[2*index:2*index+2])]


def replace_one(source, old, new):
    assert source.count(old) == 1, old
    return source.replace(old, new)


def prepare(repo, old_cases, replication, stockfish):
    control_pgndirs = sorted(replication.glob("cpu*/match.pgn"))
    cases = build_cases(repo, old_cases, control_pgndirs)
    assert sha(stockfish) == SF
    blob = subprocess.check_output(["git", "-C", str(repo), "archive", "--format=zip", PIN, "sage_epyc"])
    (ROOT / "engines/pin").mkdir(parents=True)
    (ROOT / "raw").mkdir()
    with ZipFile(io.BytesIO(blob)) as archive:
        for name in archive.namelist():
            path = Path(name)
            if len(path.parts) == 2 and path.suffix in (".py", ".npz"):
                (ROOT / "engines/pin" / path.name).write_bytes(archive.read(name))
    pin = ROOT / "engines/pin"
    assert sha(pin / "weights.npz") == NET
    source = (pin / "zsearch.py").read_text(encoding="utf-8")
    original = "                red -= hscore // LMR_HIST_DIV\n"
    modified = replace_one(source, original,
                           "                if not -LMR_HIST_DIV < hscore < 0:\n    " + original)
    instrumented = replace_one(source, "SI_SIZE = 12\n",
                               "SI_LMR_QUIET, SI_LMR_MILD, SI_LMR_EXTRA = range(12, 15)\nSI_SIZE = 15\n")
    instrumented = replace_one(instrumented, original,
                               "                sinfo[SI_LMR_QUIET] += 1\n" + original)
    instrumented = replace_one(instrumented, "            if red < 0:\n", """            if is_quiet and -LMR_HIST_DIV < hscore < 0:
                sinfo[SI_LMR_MILD] += 1
                if 0 < red <= new_depth - 1:
                    sinfo[SI_LMR_EXTRA] += 1
            if red < 0:
""")
    for label, new_source in (("candidate", modified), ("probe", instrumented)):
        directory = ROOT / "engines" / label
        shutil.copytree(pin, directory)
        (directory / "zsearch.py").write_text(new_source, encoding="utf-8", newline="\n")
        patch = difflib.unified_diff(source.splitlines(keepends=True), new_source.splitlines(keepends=True),
                                    fromfile="a/sage_epyc/zsearch.py", tofile="b/sage_epyc/zsearch.py")
        (ROOT / f"{label}.patch").write_text("".join(patch), encoding="utf-8", newline="\n")
    write("cases.json", cases)
    write("plan.json", dict(
        seed=SEED, hard_ms=HARD_MS, soft_ms=10*HARD_MS, history_prime_depth=8,
        history_prime_last_own_turns=3, probe_depth=PROBE_DEPTH, source=PIN, net=NET,
        cpus=CPUS, engine_threads=1, repetitions=2, allow_rescue=False,
        schedule="four phases, ABBA on even lanes and BAAB on odd lanes; rotate positions",
        oracle_depths=ORACLE_DEPTHS, oracle_hash_mib=64, oracle_threads=1, stockfish_sha256=SF,
        advance="At least 3 losses improved by >=30 cp at both oracle depths in both repetitions, "
                "no case regressed by >=30 cp in both repetitions, and at least two more wins than "
                "losses across the holdout in each repetition.",
        cases_sha256=sha(ROOT / "cases.json"),
        corpus={p.name: sha(p) for p in (repo / "analysis/mistakes.csv",
                repo / "analysis/sage_replay_scores.csv", repo / "analysis/games_summary.csv", old_cases)},
        controls={p.parent.name: sha(p) for p in control_pgndirs},
        engines={label: {p.name: sha(p) for p in (ROOT / "engines" / label).iterdir()}
                 for label in (*ARMS, "probe")}))
    print("Plan fixed.", Counter((r["group"], bool(r["prefix"])) for r in cases), flush=True)


def pin_process(cpu):
    if not ctypes.windll.kernel32.SetProcessAffinityMask(ctypes.c_void_p(-1), ctypes.c_size_t(1 << cpu)):
        raise ctypes.WinError()


def engine_start(arm):
    for key in tuple(os.environ):
        if key.upper().startswith("SAGE_"):
            del os.environ[key]
    os.environ["SAGE_NUMBA_CACHE"] = "1"
    directory = ROOT / "engines" / arm
    os.environ["NUMBA_CACHE_DIR"] = str(directory / "__numba_cache__")
    expected = read("plan.json")["engines"][arm]
    assert all(sha(directory / name) == digest for name, digest in expected.items())
    sys.path.insert(0, str(directory))
    from agent import ENGINE
    return ENGINE


def engine_position(engine, case):
    engine.new_game()
    engine.sinfo[:] = 0
    engine.last_move = 0
    prefix = case["prefix"]
    side = case["fen"].split()[1]
    for step, fen in enumerate(prefix):
        if fen.split()[1] == side and len(prefix) - step <= 6:
            engine.search(fen, 60000, 60000, max_depth=8, allow_rescue=False)
            assert not engine.last_info["stats"]["stop"]
        else:
            engine.set_position(fen)


def worker(arm, lane, phase):
    pin_process(CPUS[lane])
    engine = engine_start(arm)
    if phase == "warm":
        return
    import chess
    import numba
    import numpy
    import zsearch

    cases = read("cases.json")
    manifest = sha(ROOT / "plan.json")
    run = phase if arm == "probe" else ("0" if int(phase) < 2 else "1")
    indices = list(range(4*lane, 4*lane + 4))
    if run == "1":
        indices.reverse()
    if arm in ARMS:
        write(f"raw/ready-{phase}-{lane}.json", {"arm": arm, "cpu": CPUS[lane]})
        deadline = time.monotonic() + 90
        while not (ROOT / f"raw/go-{phase}.json").is_file():
            if time.monotonic() > deadline:
                raise RuntimeError("Worker timed out at launch barrier")
            time.sleep(0.01)
    result = []
    for index in indices:
        case = cases[index]
        engine_position(engine, case)
        start = time.perf_counter()
        cpu_start = time.process_time()
        if arm == "probe":
            move, score, depth = engine.search(case["fen"], 60000, 60000, max_depth=PROBE_DEPTH,
                                                allow_rescue=False)
        else:
            move, score, depth = engine.search(case["fen"], 10*HARD_MS, HARD_MS, allow_rescue=False)
        elapsed = (time.perf_counter() - start) * 1000
        cpu_ms = (time.process_time() - cpu_start) * 1000
        assert not engine.last_info["fallback"]
        assert chess.Move.from_uci(move) in chess.Board(case["fen"]).legal_moves
        item = dict(case=index, move=move, score=score, depth=depth,
                    wall_ms=round(elapsed, 3), cpu_ms=round(cpu_ms, 3), info=engine.last_info)
        if arm == "probe":
            assert not engine.last_info["stats"]["stop"]
            item.update(quiet=int(engine.sinfo[zsearch.SI_LMR_QUIET]),
                        mild=int(engine.sinfo[zsearch.SI_LMR_MILD]),
                        extra=int(engine.sinfo[zsearch.SI_LMR_EXTRA]))
        result.append(item)
    write(f"raw/{arm}-{phase}-{lane}.json", dict(
        rows=result, cpu=CPUS[lane], arm=arm, replicate=run, phase=phase, plan=manifest,
        versions=dict(python=platform.python_version(), numpy=numpy.__version__, numba=numba.__version__,
                      chess=chess.__version__)))


def job(kind, *args, log):
    with (ROOT / "raw" / log).open("w", encoding="utf-8") as stream:
        return subprocess.Popen([sys.executable, str(Path(__file__).resolve()), kind, *map(str, args)],
                                stdout=stream, stderr=subprocess.STDOUT)


def wait_all(processes):
    codes = [process.wait(timeout=180) for process in processes]
    if any(codes):
        raise RuntimeError(f"Worker failures {codes}. See raw logs.")


def search():
    wait_all([job("worker", arm, lane, "warm", log=f"warm-{arm}.log")
              for lane, arm in enumerate((*ARMS, "probe"))])
    for phase in range(4):
        processes = []
        for lane in range(len(CPUS)):
            swap = phase in (1, 2)
            arm = ARMS[(lane % 2) ^ swap]
            processes.append(job("worker", arm, lane, phase, log=f"timed-{phase}-{lane}.log"))
        deadline = time.monotonic() + 90
        while not all((ROOT / f"raw/ready-{phase}-{lane}.json").is_file() for lane in range(len(CPUS))):
            if any(process.poll() not in (None, 0) for process in processes) or time.monotonic() > deadline:
                raise RuntimeError(f"Launch failed in phase {phase}. See raw logs.")
            time.sleep(0.05)
        write(f"raw/go-{phase}.json", {"time_ns": time.time_ns()})
        wait_all(processes)
        print(f"Timed phase {phase + 1}/4 complete", flush=True)
    wait_all([job("worker", "probe", lane, "probe", log=f"probe-{lane}.log")
              for lane in range(len(CPUS))])
    print("Fixed-depth firing counts complete", flush=True)


def group_runs():
    manifest = sha(ROOT / "plan.json")
    cases = read("cases.json")
    assert sha(ROOT / "cases.json") == read("plan.json")["cases_sha256"]
    arms = defaultdict(dict)
    for path in (ROOT / "raw").glob("*.json"):
        if not path.name.startswith(("pin-", "candidate-", "probe-")):
            continue
        run = read(path)
        assert run["plan"] == manifest
        results = arms[(run["arm"], run["replicate"])]
        for row in run["rows"]:
            assert row["case"] not in results
            results[row["case"]] = row
    assert set(arms) == {("probe", "probe"), *((arm, rep) for arm in ARMS for rep in ("0", "1"))}
    assert all(set(results) == set(range(len(cases))) for results in arms.values())
    return arms


def grade_lane(stockfish, lane):
    pin_process(CPUS[lane])
    import chess
    import chess.engine

    arms = group_runs()
    graded = []
    with chess.engine.SimpleEngine.popen_uci(str(stockfish), cwd=stockfish.parent, timeout=90) as engine:
        engine.configure({"Threads": 1, "Hash": 64})
        for index in range(4*lane, 4*lane + 4):
            case = read("cases.json")[index]
            prefix = case["prefix"]
            board = chess.Board(prefix[0] if prefix else case["fen"])
            for target_fen in [*prefix[1:], case["fen"]] if prefix else []:
                target = chess.Board(target_fen).fen()
                options = []
                for move in board.legal_moves:
                    board.push(move)
                    if board.fen() == target:
                        options.append(move)
                    board.pop()
                assert len(options) == 1, (index, target_fen)
                board.push(options[0])
            assert board.fen() == chess.Board(case["fen"]).fen()
            played = {arms[(arm, rep)][index]["move"] for arm in ARMS for rep in ("0", "1")}
            scores = {}
            if len(played) > 1:
                for uci in sorted(played):
                    move = chess.Move.from_uci(uci)
                    for depth in ORACLE_DEPTHS:
                        engine.configure({"Clear Hash": None})
                        info = engine.analyse(board, chess.engine.Limit(depth=depth), root_moves=[move])
                        score = info["score"].pov(board.turn)
                        assert info["depth"] == depth and info["pv"][0] == move
                        assert not (info.get("upperbound") or info.get("lowerbound"))
                        scores.setdefault(uci, {})[depth] = dict(
                            cp=score.score(mate_score=10000), mate=score.mate(), nodes=info["nodes"],
                            pv=[m.uci() for m in info["pv"]])
            graded.append(dict(case=index, moves=sorted(played), scores=scores))
    write(f"raw/oracle-{lane}.json", graded)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=("prepare", "search", "worker", "grade", "oracle"))
    parser.add_argument("args", nargs="*")
    cli = parser.parse_args()
    if cli.action == "prepare":
        prepare(*(Path(arg).resolve() for arg in cli.args))
    elif cli.action == "search":
        search()
    elif cli.action == "worker":
        arm, lane, phase = cli.args
        worker(arm, int(lane), phase)
    elif cli.action == "grade":
        stockfish = Path(cli.args[0]).resolve()
        assert sha(stockfish) == SF
        wait_all([job("oracle", stockfish, lane, log=f"oracle-{lane}.log") for lane in range(len(CPUS))])
    else:
        stockfish, lane = cli.args
        grade_lane(Path(stockfish), int(lane))


if __name__ == "__main__":
    main()

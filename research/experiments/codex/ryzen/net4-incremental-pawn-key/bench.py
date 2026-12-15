"""Fixed-depth and equal-time Ryzen comparison of the isolated staged candidate."""

import argparse
from contextlib import ExitStack
import ctypes
import hashlib
import json
import os
from pathlib import Path
import statistics
import subprocess
import sys
import time


ROOT = Path(__file__).resolve().parent
ARMS = ("pin", "candidate")
CPUS = (0, 2, 4, 6, 8, 10)
DEPTH = 16
HARD_MS = 1500
ORACLE_HASH = "c86215fa1977d53b82ed854540a4c7b025be4cd042276c85ba3de53fb9118911"


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def read(name):
    return json.loads((ROOT / name).read_bytes())


def write(name, data):
    path = ROOT / name
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    temporary.replace(path)


def pin(lane):
    if not ctypes.windll.kernel32.SetProcessAffinityMask(ctypes.c_void_p(-1), ctypes.c_size_t(1 << CPUS[lane])):
        raise ctypes.WinError()


def start_engine(arm):
    for key in tuple(os.environ):
        if key.upper().startswith("SAGE_"):
            del os.environ[key]
    directory = ROOT / "engines" / arm
    os.environ["SAGE_NUMBA_CACHE"] = "1"
    os.environ["NUMBA_CACHE_DIR"] = str(directory / "__numba_cache__")
    expected = read("plan.json")["engines"][arm]
    assert all(sha(directory / name) == digest for name, digest in expected.items())
    sys.path.insert(0, str(directory))
    start = time.perf_counter()
    from agent import ENGINE
    return ENGINE, time.perf_counter() - start


def prime(engine, case):
    engine.new_game()
    engine.sinfo[:] = 0
    engine.last_move = 0
    side = case["fen"].split()[1]
    for step, fen in enumerate(case["prefix"]):
        if fen.split()[1] == side and len(case["prefix"]) - step <= 6:
            engine.search(fen, 60000, 60000, max_depth=8, allow_rescue=False)
            assert not engine.last_info["stats"]["stop"]
        else:
            engine.set_position(fen)


def arm_for(lane, phase):
    return ARMS[([0, 1, 1, 0][phase] + lane) % 2]


def worker(mode, lane, phase):
    pin(lane)
    arm = arm_for(lane, phase)
    engine, loaded = start_engine(arm)
    if mode == "warm":
        write(f"raw/init-{arm}.json", dict(arm=arm, seconds=loaded, cpu=CPUS[lane]))
        return

    import chess
    import numba
    import numpy
    from zboard import ST_HISTLEN, ST_PLY, compute_hash

    cases_file = f"{mode}-cases.json"
    plan = read("plan.json")
    assert sha(ROOT / cases_file) == plan[f"{mode}_cases_sha256"]
    cases = read(cases_file)
    indices = [index for index in range(len(cases)) if index % len(CPUS) == lane]
    if phase >= 2:
        indices.reverse()
    write(f"raw/{mode}-{phase}-{lane}-ready.json", dict(arm=arm))
    boundary = time.monotonic() + 120
    while not (ROOT / f"raw/{mode}-{phase}-go.json").exists():
        if time.monotonic() > boundary:
            raise TimeoutError("No launch barrier signal")
        time.sleep(0.01)

    rows = []
    for index in indices:
        case = cases[index]
        prime(engine, case)
        start = time.perf_counter_ns()
        cpu_start = time.process_time_ns()
        if mode == "fixed":
            move, score, depth = engine.search(case["fen"], 60000, 60000, max_depth=DEPTH, allow_rescue=False)
        else:
            move, score, depth = engine.search(case["fen"], HARD_MS * 10, HARD_MS, allow_rescue=False)
        wall_ms = (time.perf_counter_ns() - start) / 1e6
        cpu_ms = (time.process_time_ns() - cpu_start) / 1e6
        info = engine.last_info
        assert chess.Move.from_uci(move) in chess.Board(case["fen"]).legal_moves, (arm, index, move)
        assert engine.st[ST_PLY] == 0
        root_hash = engine.hs[engine.st[ST_HISTLEN]]
        assert root_hash == compute_hash(engine.bd, engine.st), (arm, index, root_hash)
        if mode == "fixed":
            assert not info["stats"]["stop"] and (depth == DEPTH or abs(score) > 29000), (index, depth, score)
        rows.append(dict(index=index, move=move, score=score, depth=depth, nodes=info["stats"]["nodes"],
                         wall_ms=wall_ms, cpu_ms=cpu_ms, stopped=bool(info["stats"]["stop"]),
                         partial=bool(info.get("partial_iteration_used", False)),
                         iterations=[{k: x[k] for k in ("move", "score_cp", "nodes", "depth")}
                                     for x in info["iterations"]]))
    write(f"raw/{mode}-{phase}-{lane}.json", dict(
        arm=arm, phase=phase, cpu=CPUS[lane], plan_sha256=sha(ROOT / "plan.json"),
        versions=dict(python=sys.version, numba=numba.__version__, numpy=numpy.__version__, chess=chess.__version__),
        rows=rows,
    ))
    print(f"{arm} {mode} phase {phase} lane {lane}: {len(rows)} legal moves", flush=True)


def run_phase(mode, phase, lanes):
    with ExitStack() as stack:
        jobs = []
        for lane in lanes:
            log = stack.enter_context((ROOT / f"raw/{mode}-{phase}-{lane}.log").open("xb"))
            command = [sys.executable, "-B", str(ROOT / "bench.py"), "worker", mode, str(lane), str(phase)]
            child = subprocess.Popen(command, cwd=ROOT, stdout=log, stderr=subprocess.STDOUT,
                                     creationflags=subprocess.CREATE_NO_WINDOW)
            jobs.append((lane, child))
        if mode != "warm":
            boundary = time.monotonic() + 120
            while not all((ROOT / f"raw/{mode}-{phase}-{lane}-ready.json").exists() for lane in lanes):
                if time.monotonic() > boundary or any(child.poll() is not None for _, child in jobs):
                    raise RuntimeError(f"Worker failed before the launch barrier in {mode} {phase}")
                time.sleep(0.025)
            write(f"raw/{mode}-{phase}-go.json", dict(phase=phase))
        print(f"Started {mode} phase {phase} on {len(jobs)} lanes", flush=True)
        exitcodes = [(lane, child.wait()) for lane, child in jobs]
        print(exitcodes, flush=True)
        if any(code for _, code in exitcodes):
            raise RuntimeError(f"Worker failed in {mode} {phase}. See raw logs.")


def run(mode):
    if mode == "warm":
        # Cold imports individually on the same lane.
        for phase in (0, 1):
            run_phase(mode, phase, (0,))
        return
    phases = range(4) if mode == "fixed" else range(2)
    for phase in phases:
        run_phase(mode, phase, range(len(CPUS)))


def pct(old, new):
    return 100 * (new / old - 1)


def summarize(mode):
    phases = range(4) if mode == "fixed" else range(2)
    plan_hash = sha(ROOT / "plan.json")
    cases = read(f"{mode}-cases.json")
    rows = {}
    for phase in phases:
        for lane, cpu in enumerate(CPUS):
            result = read(f"raw/{mode}-{phase}-{lane}.json")
            assert result["cpu"] == cpu and result["arm"] == arm_for(lane, phase)
            assert result["plan_sha256"] == plan_hash
            for row in result["rows"]:
                assert row["index"] % len(CPUS) == lane
                key = phase // 2, row["index"], result["arm"]
                assert key not in rows
                rows[key] = row
    comparisons = []
    for index, case in enumerate(cases):
        for repeat in range(len(phases)//2):
            old, new = (rows[repeat, index, arm] for arm in ARMS)
            pairs = list(zip(old["iterations"], new["iterations"]))
            comparisons.append(dict(
                case=index, group=case["group"], repeat=repeat, pin=old["move"], candidate=new["move"],
                wall_pct=pct(old["wall_ms"], new["wall_ms"]),
                cpu_pct=pct(old["cpu_ms"], new["cpu_ms"]) if min(old["cpu_ms"], new["cpu_ms"]) > 0 else None,
                pin_cpu_ms=old["cpu_ms"], candidate_cpu_ms=new["cpu_ms"],
                node_pct=pct(old["nodes"], new["nodes"]),
                wall_per_node_pct=pct(old["wall_ms"]/old["nodes"], new["wall_ms"]/new["nodes"]),
                pin_ms=old["wall_ms"], candidate_ms=new["wall_ms"],
                pin_depth=old["depth"], candidate_depth=new["depth"],
                pin_score=old["score"], candidate_score=new["score"],
                iterations_compared=len(pairs),
                iterations_exact=sum(before == after for before, after in pairs),
                first_different_depth=next((before["depth"] for before, after in pairs if before != after), None),
            ))
    metrics = ("wall_pct", "cpu_pct", "node_pct", "wall_per_node_pct")

    def aggregate(sample):
        values = {field: [row[field] for row in sample if row[field] is not None] for field in metrics}
        return dict(
            comparisons=len(sample),
            faster=sum(row["wall_pct"] < 0 for row in sample),
            same_move=sum(row["pin"] == row["candidate"] for row in sample),
            iterations_compared=sum(row["iterations_compared"] for row in sample),
            iterations_exact=sum(row["iterations_exact"] for row in sample),
            median={field: statistics.median(observations) if observations else None
                    for field, observations in values.items()},
            cpu_comparisons=len(values["cpu_pct"]),
            median_depth={arm: statistics.median(row[f"{arm}_depth"] for row in sample) for arm in ARMS},
            min_wall_pct=min(row["wall_pct"] for row in sample),
            max_wall_pct=max(row["wall_pct"] for row in sample),
            max_ms={arm: max(row[f"{arm}_ms"] for row in sample) for arm in ARMS},
        )

    groups = dict(all=aggregate(comparisons))
    for group in sorted({row["group"] for row in comparisons}):
        groups[group] = aggregate([row for row in comparisons if row["group"] == group])
    for repeat in range(len(phases)//2):
        groups[f"repeat_{repeat}"] = aggregate([row for row in comparisons if row["repeat"] == repeat])
    write(f"{mode}-summary.json", dict(groups=groups, comparisons=comparisons))
    print(json.dumps(groups, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    subs = parser.add_subparsers(dest="command", required=True)
    for name in ("run", "summarize", "worker"):
        current = subs.add_parser(name)
        current.add_argument("mode", choices=("fixed", "timed", "warm"))
        if name == "worker":
            current.add_argument("lane", type=int)
            current.add_argument("phase", type=int)
    args = parser.parse_args()
    if args.command == "worker":
        worker(args.mode, args.lane, args.phase)
    elif args.command == "run":
        run(args.mode)
    else:
        summarize(args.mode)


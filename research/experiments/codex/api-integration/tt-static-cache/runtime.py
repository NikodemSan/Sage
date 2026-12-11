"""Balanced six-core fixed-depth runtime comparison of three Net 4 builds."""

import argparse
import itertools
import json
import os
from pathlib import Path
import random
import shutil
import subprocess
import sys
import time

from probe_cache import COUNTERS, DIAGNOSTICS, NET, STUDY, digest, replace, split_eval, split_search


ARMS = ("exact_tag", "pre_fade", "untagged")
CPUS = (0, 2, 4, 6, 8, 10)
STAGES = (18, 12)
HERE = Path(__file__).resolve().parent
CASES = DIAGNOSTICS / "raw/cases.json"


def read(path):
    return json.loads(path.read_bytes())


def write(path, data):
    path.write_text(json.dumps(data, sort_keys=True, indent=2) + "\n", encoding="utf-8", newline="\n")


def sources(directory):
    return {path.name: digest(path) for path in sorted(directory.iterdir())
            if path.suffix == ".py" or path.name == "weights.npz"}


def uninstrument(source):
    declarations = "\n".join(f"SI_{name.upper()} = {i}" for i, name in enumerate(COUNTERS, 12))
    source = replace(source, f"{declarations}\nSI_SIZE = {12 + len(COUNTERS)}", "SI_SIZE = 12")
    for line in (
        "            sinfo[SI_PRE_FADE_CALLS] += 1\n",
        "            sinfo[SI_OUT_OF_RANGE] += pre_fade <= TT_STATIC_NONE or pre_fade > 32767\n",
        "        else:\n            sinfo[SI_STATIC_HITS] += 1\n            sinfo[SI_CROSS_CLOCK_HITS] += not tt_hit\n",
    ):
        source = replace(source, line, "", 2)
    assert all(f"SI_{name.upper()}" not in source for name in COUNTERS)
    return source


def prepare(scratch, out):
    frozen = scratch / "frozen"
    subprocess.run([sys.executable, "-B", str(STUDY / "screen.py"), "prepare", str(frozen)], check=True)
    published = read(STUDY / "clock-tag-paired/plan.json")["sources"]
    assert all(read(frozen / "sources.json")[variant] == hashes for variant, hashes in published.items())
    for arm, source in zip(ARMS, ("combination-clock", "combination-clock", "combination"), strict=True):
        engine = scratch / arm
        shutil.copytree(frozen / source / "sage_epyc", engine)
        assert digest(engine / "weights.npz") == NET
        if arm != "pre_fade":
            continue
        search, evaluation = engine / "zsearch.py", engine / "zeval.py"
        validated = read(HERE / "raw/manifest.json")["split_cross_clock"]
        search.write_text(split_search(search.read_text(encoding="utf-8"), True), encoding="utf-8", newline="\n")
        evaluation.write_text(split_eval(evaluation.read_text(encoding="utf-8")), encoding="utf-8", newline="\n")
        assert all(digest(engine / name) == sha256 for name, sha256 in validated.items())
        search.write_text(uninstrument(search.read_text(encoding="utf-8")), encoding="utf-8", newline="\n")
    out.mkdir()
    plan = dict(arms=ARMS, cpus=CPUS, depths=STAGES, cases_sha256=digest(CASES), seed=403, timeout_ms=60000,
                waves=[dict(zip(CPUS, column, strict=True)) for column in zip(*itertools.permutations(ARMS), strict=True)],
                clock_ns="perf_counter_ns", secondary_clock_ns="process_time_ns", warmup_depth=8,
                sources={arm: sources(scratch / arm) for arm in ARMS})
    write(out / "plan.json", plan)


def load_plan(out):
    path = out / "plan.json"
    plan = read(path)
    assert plan["cases_sha256"] == digest(CASES)
    return plan, digest(path)


def worker(scratch, out, wave, cpu):
    sys.path.insert(0, str(STUDY))
    from longer_trial import pin_cpu

    pin_cpu(cpu)
    for name in tuple(os.environ):
        if name.upper().startswith("SAGE_"):
            del os.environ[name]
    for name in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "NUMBA_NUM_THREADS"):
        os.environ[name] = "1"
    os.environ["SAGE_NUMBA_CACHE"] = "0"

    plan, plan_sha = load_plan(out.parent)
    arm = plan["waves"][wave][str(cpu)]
    directory = scratch / arm
    assert sources(directory) == plan["sources"][arm]
    sys.path.insert(0, str(directory))
    from agent import ENGINE as engine
    import chess
    import llvmlite
    import numba
    import numpy
    import platform
    import zboard
    import zsearch

    assert zsearch.SI_SIZE == 12
    cases = read(CASES)
    inputs = []
    for case in cases:
        hashes = []
        for fen in case["history"]:
            zboard.set_fen(engine.bd, engine.st, fen)
            hashes.append(int(zboard.compute_hash(engine.bd, engine.st)))
        inputs.append((case, hashes))
    random.Random(plan["seed"] + cpu).shuffle(inputs)
    budgets = (plan["timeout_ms"],) * 2

    def search(fen, hashes, index, depth):
        engine.game_hashes = hashes[:index]
        cpu_start = time.process_time_ns()
        elapsed_start = time.perf_counter_ns()
        move, score, reached = engine.search(fen, *budgets, max_depth=depth, allow_rescue=False)
        elapsed_ns = time.perf_counter_ns() - elapsed_start
        cpu_ns = time.process_time_ns() - cpu_start
        assert engine.game_hashes == hashes[:index + 1]
        assert chess.Move.from_uci(move) in chess.Board(fen).legal_moves
        assert not engine.last_info["stats"]["stop"] and reached == depth
        return dict(move=move, score_cp=score, depth=reached, nodes=engine.last_info["stats"]["nodes"],
                    iterations=[{k: v for k, v in it.items() if k != "ms"} for it in engine.last_info["iterations"]],
                    elapsed_ns=elapsed_ns, cpu_ns=cpu_ns)

    def reset():
        engine.new_game()
        engine.sinfo[:] = 0
        engine.last_move = 0

    # Exercise normal iteration and TT allocation before the common start gate.
    reset()
    case, hashes = inputs[0]
    search(case["history"][0], hashes, 0, 12)
    rows = [dict(arm=arm, wave=wave, cpu=cpu, plan_sha256=plan_sha,
                 env=dict(platform=platform.system(), build=platform.version(), python=platform.python_version(),
                          chess=chess.__version__, numpy=numpy.__version__, numba=numba.__version__,
                          llvmlite=llvmlite.__version__))]
    for depth in plan["depths"]:
        (out / f"{depth}-cpu{cpu}.ready").touch()
        gate = out / f"{depth}.go"
        while not gate.exists():
            time.sleep(0.02)
        for case, hashes in inputs:
            modes = ("cold", "warm") if depth == 12 else ("warm",)
            for mode in modes:
                if mode == "warm" and not case["warm_indices"]:
                    continue
                reset()
                fens = case["history"]
                warm = [search(fens[i], hashes, i, plan["warmup_depth"]) for i in case["warm_indices"]] if mode == "warm" else []
                target = search(fens[-1], hashes, len(fens) - 1, depth)
                rows.append(dict(opening=case["opening"], role=case["role"], ply=case["ply"],
                                 regime=mode, depth=depth, warm=warm, target=target))
    with (out / f"cpu{cpu}.jsonl").open("w", encoding="utf-8", newline="\n") as stream:
        for row in rows:
            print(json.dumps(row, sort_keys=True), file=stream)


def available_memory():
    # GlobalMemoryStatusEx gives available physical bytes without shell or app activity.
    if sys.platform != "win32":
        return None
    import ctypes

    class MemoryStatus(ctypes.Structure):
        _fields_ = [("length", ctypes.c_uint32), ("load", ctypes.c_uint32), ("totals", ctypes.c_uint64 * 7)]

    status = MemoryStatus()
    status.length = ctypes.sizeof(status)
    if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
        raise ctypes.WinError()
    return int(status.totals[1])


def run(scratch, out):
    plan, _ = load_plan(out)
    telemetry = []

    def sample(wave, event):
        memory = available_memory()
        telemetry.append(dict(wave=wave, event=event, available_physical_bytes=memory))
        if memory is not None and memory < 2 * 1024**3:
            raise RuntimeError(f"Insufficient available physical memory: {memory}")

    for wave, assignments in enumerate(plan["waves"]):
        stage = out / f"wave{wave}"
        stage.mkdir()
        processes = []
        try:
            sample(wave, "before_workers")
            for cpu in plan["cpus"]:
                with (stage / f"cpu{cpu}.stderr").open("wb") as log:
                    processes.append(subprocess.Popen([sys.executable, "-B", __file__, "worker", str(scratch),
                                                       str(stage), "--wave", str(wave), "--cpu", str(cpu)],
                                                      stderr=log))
            for depth in plan["depths"]:
                cutoff = time.monotonic() + 180
                while not all((stage / f"{depth}-cpu{cpu}.ready").exists() for cpu in plan["cpus"]):
                    if any(process.poll() is not None for process in processes) or time.monotonic() > cutoff:
                        raise RuntimeError(f"Wave {wave} failed to reach the D{depth} gate")
                    time.sleep(0.1)
                sample(wave, f"before_D{depth}")
                (stage / f"{depth}.go").touch()
            for process in processes:
                if process.wait(timeout=180):
                    raise RuntimeError(f"Wave {wave} worker failed")
            sample(wave, "complete")
            print(f"Wave {wave + 1} complete on CPUs {', '.join(assignments)}", flush=True)
        finally:
            for process in processes:
                if process.poll() is None:
                    process.terminate()
                    process.wait(timeout=10)
            write(out / "memory.json", telemetry)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=("prepare", "run", "worker"))
    parser.add_argument("scratch", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--wave", type=int)
    parser.add_argument("--cpu", choices=CPUS, type=int)
    args = parser.parse_args()
    scratch, out = args.scratch.resolve(), args.out.resolve()
    if args.mode == "prepare":
        prepare(scratch, out)
    elif args.mode == "run":
        run(scratch, out)
    else:
        worker(scratch, out, args.wave, args.cpu)

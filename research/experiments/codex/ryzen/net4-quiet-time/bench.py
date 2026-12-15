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
DEPTH = 14
HARD_MS = 1500
ORACLE_HASH = "c86215fa1977d53b82ed854540a4c7b025be4cd042276c85ba3de53fb9118911"


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def read(name):
    return json.loads((ROOT / name).read_bytes())


def write(name, data):
    path = ROOT / name
    assert not path.exists(),path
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
    directory = ROOT / "engines" / arm if arm!="trace" else ROOT.parent/"net4-quiet-budget"/"engines"/"pin"
    os.environ["SAGE_NUMBA_CACHE"] = "1"
    os.environ["NUMBA_CACHE_DIR"] = str(ROOT/"cache"/arm)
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
    arm = ("pin","candidate","trace")[lane] if mode=="verify" else arm_for(lane, phase)
    engine, loaded = start_engine(arm)
    if mode == "verify":
        assert sha(ROOT/"fixed-cases.json")==read("plan.json")["fixed_cases_sha256"]
        out=[]
        for i, case in enumerate(read("fixed-cases.json")):
            for variant in ((0,4) if arm=="trace" else ((0,) if arm=="pin" else (4,))):
                kw=dict(watch=(0,0,variant,0)) if arm=="trace" else {}
                engine.new_game();engine.sinfo[:]=0;engine.last_move=0
                for step,fen in enumerate(case["prefix"]):
                    if fen.split()[1]==case["fen"].split()[1] and len(case["prefix"])-step<=6:
                        engine.search(fen,60000,60000,max_depth=8,allow_rescue=False,**kw)
                    else:engine.set_position(fen)
                m,score,d=engine.search(case["fen"],60000,60000,max_depth=DEPTH,allow_rescue=False,**kw)
                assert not engine.last_info["stats"]["stop"]
                out.append(dict(index=i,policy=variant,move=m,depth=d,score=score,nodes=engine.last_info["stats"]["nodes"],
                                iterations=[[v["move"],v["depth"],v["score_cp"],v["nodes"]] for v in engine.last_info["iterations"]]))
        write(f"raw/check-{arm}.json",dict(seconds=loaded,arm=arm,rows=out,plan=sha(ROOT/"plan.json")))
        return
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
    write(f"raw/{mode}-{phase}-{lane}-ready.json", dict(arm=arm,seconds=loaded))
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
        if mode == "timed":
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



def checked():
    out={arm:read(f"raw/check-{arm}.json") for arm in (*ARMS,"trace")}
    assert all(v["plan"]==sha(ROOT/"plan.json") for v in out.values())
    for policy,arm in [(0,"pin"),(4,"candidate")]:
        assert out[arm]["rows"]==[v for v in out["trace"]["rows"] if v["policy"]==policy]
        assert len(out[arm]["rows"])==12
    print("All 24 control replays identical",flush=True)

if __name__=="__main__":
    plan=read("plan.json")
    assert all(sha(ROOT/k)==v for k,v in plan["scripts"].items())
    if sys.argv[1]=="worker":worker(sys.argv[2],int(sys.argv[3]),int(sys.argv[4]))
    elif sys.argv[1]=="verify":
        run_phase("verify",0,(0,1,2));checked()
    elif sys.argv[1]=="timed":
        checked()
        for phase in range(4):run_phase("timed",phase,range(6))

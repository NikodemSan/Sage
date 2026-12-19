"""Verify six-core resource headroom and establish a detached match startup."""

import argparse
from concurrent.futures import ThreadPoolExecutor, wait
import ctypes
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import subprocess
import sys
import time

from runner import json_file, read_json, sha

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "evidence"
PLAN = read_json(OUT / "plan.json")
KERNEL = ctypes.WinDLL("kernel32", use_last_error=True)
KERNEL.OpenProcess.argtypes = (ctypes.c_uint32, ctypes.c_int, ctypes.c_uint32)
KERNEL.OpenProcess.restype = ctypes.c_void_p
KERNEL.GetProcessAffinityMask.argtypes = (
    ctypes.c_void_p, ctypes.POINTER(ctypes.c_size_t), ctypes.POINTER(ctypes.c_size_t)
)
KERNEL.CloseHandle.argtypes = (ctypes.c_void_p,)


class MemoryStatus(ctypes.Structure):
    _fields_ = [
        ("length", ctypes.c_uint32), ("load", ctypes.c_uint32),
        *((name, ctypes.c_uint64) for name in ("total_phys", "avail_phys", "total_page", "avail_page",
                                                "total_virtual", "avail_virtual", "avail_ext")),
    ]


def free_gib():
    memory = MemoryStatus()
    memory.length = ctypes.sizeof(memory)
    if not KERNEL.GlobalMemoryStatusEx(ctypes.byref(memory)):
        raise ctypes.WinError(ctypes.get_last_error())
    return memory.avail_phys / 2**30


def utc_now():
    return datetime.now(timezone.utc).isoformat()


def preflight():
    def run_smoke(cpu):
        command = [sys.executable, "-B", str(ROOT / "runner.py"), "smoke",
                   str(ROOT / "engines"), str(OUT), str(cpu)]
        thread_env = dict.fromkeys(("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMBA_NUM_THREADS"), "1")
        with (OUT / f"preflight-cpu{cpu}.log").open("xb") as log:
            subprocess.run(command, env={**os.environ, **thread_env}, stdout=log, stderr=log,
                           check=True, timeout=120, creationflags=subprocess.CREATE_NO_WINDOW)
        return read_json(OUT / f"preflight-cpu{cpu}.json")

    started = utc_now()
    initial = free_gib()
    samples = [initial]
    with ThreadPoolExecutor(max_workers=len(PLAN["lanes"])) as pool:
        jobs = [pool.submit(run_smoke, cpu) for cpu in PLAN["lanes"]]
        pending = jobs
        while pending:
            _, pending = wait(pending, timeout=1)
            samples.append(free_gib())
        result = [job.result() for job in jobs]
    imports = {row["cpu"]: row["imports_ms"] for row in result}
    json_file(OUT / "preflight-host.json", dict(started_utc=started, initial_free_gib=initial,
                                              minimum_free_gib=min(samples), imports_ms=imports))
    print(f"Valid API reply from both builds on all six lanes; min free {min(samples):.2f} GiB.")
    print(f"Longest import {max(t for row in imports.values() for t in row.values()) / 1000:.2f} s.")


def affinity(pid):
    handle = KERNEL.OpenProcess(0x0400, False, pid)
    if not handle:
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        actual, system = ctypes.c_size_t(), ctypes.c_size_t()
        if not KERNEL.GetProcessAffinityMask(handle, ctypes.byref(actual), ctypes.byref(system)):
            raise ctypes.WinError(ctypes.get_last_error())
        return actual.value
    finally:
        KERNEL.CloseHandle(handle)


def verify_launch():
    launch = read_json(OUT / "launch.json")
    plan_hash = sha(OUT / "plan.json")
    ready = {}
    end = time.monotonic() + 75
    while len(ready) < len(PLAN["lanes"]):
        status = read_json(OUT / "job-status.json")
        if status["status"] not in ("launching", "running"):
            raise RuntimeError(status)
        if time.monotonic() > end:
            raise TimeoutError(f"Startup verified on {sorted(ready)}; see per-core logs")
        for cpu in PLAN["lanes"]:
            if cpu in ready:
                continue
            path = OUT / f"cpu{cpu}" / "match.jsonl"
            if not path.exists():
                continue
            with path.open(encoding="utf-8") as stream:
                lines = [stream.readline() for _ in range(4)]
            if not all(line.endswith("\n") for line in lines):
                continue
            setup, first_import, second_import, move = map(json.loads, lines)
            assert setup["event"] == "setup" and setup["cpu"] == cpu
            assert setup["plan_sha256"] == plan_hash
            scheduled = PLAN["schedule"][str(cpu)][0]
            for side, row in zip(("white", "black"), (first_import, second_import)):
                assert row["event"] == "init" and row["accepted"] and row["error"] is None, row
                assert row["engine"] == scheduled[side] and row["pair"] == scheduled["round"]
            assert move["event"] == "move" and move["failure"] is None and move["pair"] == scheduled["round"], move
            assert move["request"]["fen"] == scheduled["fen"]
            mask = affinity(setup["pid"])
            assert mask == 1 << cpu
            ready[cpu] = dict(pid=setup["pid"], affinity_mask=mask, round=move["pair"],
                              opening=scheduled["opening"], first_move=move["response"]["move"],
                              imports_ms={row["engine"]: row["elapsed_ms"] for row in (first_import, second_import)})
        if len(ready) < len(PLAN["lanes"]):
            time.sleep(1)

    status = read_json(OUT / "job-status.json")
    assert status["status"] == "running" and status["pid"] == launch["pid"]
    assert status["cores"] == launch["cores"] == PLAN["lanes"]
    json_file(OUT / "launch-verification.json", dict(utc=utc_now(), supervisor=status, plan_sha256=plan_hash,
                                                   first_move_by_cpu=ready, free_gib=free_gib()))
    print(json.dumps(dict(supervisor=status["pid"], verified_cores=sorted(ready),
                          first_moves={cpu: row["first_move"] for cpu, row in ready.items()})))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=("preflight", "verify"))
    if parser.parse_args().mode == "preflight":
        preflight()
    else:
        verify_launch()

"""Alternate warmed fixed-depth engines on one CPU and save JSONL samples."""

import argparse
from contextlib import ExitStack
import json
import os
from pathlib import Path
import subprocess
import sys

TEST = Path(__file__).resolve().parents[5] / "testing" / "terminal_scoring.py"


def start(stack, directory, output, depth, cpu):
    out = stack.enter_context(output.open("x", encoding="utf-8"))
    p = stack.enter_context(subprocess.Popen(
        [sys.executable, "-B", str(TEST), "bench", "--engine-dir", str(directory),
         "--expanded", "--depth", str(depth), "--cpu", str(cpu), "--worker"],
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, encoding="utf-8",
        env={**os.environ, "PYTHONUNBUFFERED": "1"},
    ))

    def event():
        line = p.stdout.readline()
        if not line:
            raise RuntimeError(f"engine stopped unexpectedly: {directory.name} ({p.poll()})")
        return json.loads(line)

    meta = event()
    out.write(json.dumps(meta) + "\n")
    ready = event()
    return p, out, event, ready["positions"]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("scratch", type=Path)
    parser.add_argument("--names", nargs="+", required=True)
    parser.add_argument("--depth", type=int, default=11)
    parser.add_argument("--rounds", type=int, default=10)
    parser.add_argument("--cpu", type=int, default=0)
    args = parser.parse_args()
    with ExitStack() as resources:
        processes = {}
        try:
            for name in args.names:
                processes[name] = start(resources, args.scratch / name / "sage_epyc",
                                        args.scratch / f"{name}-paired.jsonl", args.depth, args.cpu)
                print(f"{name}: warm", flush=True)
            for i in range(args.rounds):
                order = args.names if i % 2 == 0 else args.names[::-1]
                for name in order:
                    p, out, event, count = processes[name]
                    p.stdin.write("round\n")
                    p.stdin.flush()
                    for _ in range(count):
                        out.write(json.dumps(event()) + "\n")
                    out.flush()
                print(f"round {i + 1}/{args.rounds}: {', '.join(order)}", flush=True)
        finally:
            for p, _, _, _ in processes.values():
                p.stdin.close()
            for p, _, _, _ in processes.values():
                if p.wait(timeout=30):
                    raise RuntimeError("Benchmark worker failed")


if __name__ == "__main__":
    main()

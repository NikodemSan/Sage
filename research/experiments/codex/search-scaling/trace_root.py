"""Trace the PVS stages of the largest root-ranking discrepancy."""

import argparse
import contextlib
import io
from pathlib import Path
import shutil
import subprocess
import sys

from force_root import substitute
from probe import NETS, choices, digest, pin, read, score_with_stockfish, write


def prepare(source, target, relaxation):
    shutil.copytree(source, target)
    search, driver = target / "zsearch.py", target / "zengine.py"
    patched = substitute(search.read_text(encoding="utf-8"), "SI_SIZE = 12", "SI_TRACE_FIRST, SI_TRACE_SECOND = 12, 13\nSI_SIZE = 14")
    patched = substitute(patched, "            if sinfo[SI_STOP] or score <= alpha:\n                break\n",
                         "            if is_root and (m == sinfo[SI_TRACE_FIRST] or m == sinfo[SI_TRACE_SECOND]):\n"
                         "                print(depth, m, legal, stage, c_depth, alpha, beta, score)\n"
                         "            if sinfo[SI_STOP] or score <= alpha:\n                break\n")
    if relaxation in (1, 2):
        reduction = "max(0, red - 1)" if relaxation == 1 else "0"
        patched = substitute(patched, "        # PVS with LMR.",
                             "        if is_root and m == sinfo[SI_TRACE_SECOND]:\n"
                             f"            red = {reduction}\n"
                             "        # PVS with LMR.")
    elif relaxation == 3:
        patched = substitute(patched, "        score = 0\n        while True:\n            c_depth = new_depth\n",
                             "        if is_root and depth == 18 and m == sinfo[SI_TRACE_SECOND]:\n"
                             "            stage = 2\n"
                             "        score = 0\n        while True:\n            c_depth = new_depth\n")
    search.write_text(patched, encoding="utf-8", newline="\n")
    patched = substitute(driver.read_text(encoding="utf-8"), "allow_rescue: bool = True) -> tuple[str, int, int]:",
                         "allow_rescue: bool = True, trace_root: tuple = ()) -> tuple[str, int, int]:")
    patched = substitute(patched, "        best_move = legal[0]\n        prev_best = 0\n",
                         "        if trace_root:\n"
                         "            codes = {zb.move_to_uci(m): m for m in legal}\n"
                         "            self.sinfo[zs.SI_TRACE_FIRST] = codes[trace_root[0]]\n"
                         "            self.sinfo[zs.SI_TRACE_SECOND] = codes[trace_root[1]]\n"
                         "        best_move = legal[0]\n        prev_best = 0\n")
    driver.write_text(patched, encoding="utf-8", newline="\n")


def worker(directory, raw, net, cpu, relaxation):
    import os

    pin(cpu)
    for name in tuple(os.environ):
        if name.upper().startswith("SAGE_"):
            del os.environ[name]
    for name in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "NUMBA_NUM_THREADS"):
        os.environ[name] = "1"
    os.environ["SAGE_NUMBA_CACHE"] = "0"
    sys.path.insert(0, str(directory))
    from agent import ENGINE as engine
    from zboard import move_to_uci

    case, = (i for i, row in enumerate(read(raw / "cases.json")) if row["game"] == 283)
    fen = read(raw / "cases.json")[case]["fen"]
    moves = ("e1d1", "e1e5")
    buffer = io.StringIO()
    with contextlib.redirect_stdout(buffer):
        _, _, depth = engine.search(fen, 60000, 60000, max_depth=18, allow_rescue=False, trace_root=moves)
    assert depth == 18 and not engine.last_info["stats"]["stop"]
    iterations = [{key: value for key, value in it.items() if key != "ms"} for it in engine.last_info["iterations"]]
    if not relaxation:
        assert iterations == choices(raw)[net][case]["iterations"]
    trace = []
    for line in buffer.getvalue().splitlines():
        depth, move, order, stage, child_depth, alpha, beta, score = map(int, line.split())
        trace.append(dict(depth=depth, move=move_to_uci(move), order=order, stage=stage, child_depth=child_depth,
                          alpha=alpha, beta=beta, score=score))
    assert {row["move"] for row in trace} == set(moves)
    label = f"{net}-relax{relaxation}" if relaxation else net
    payload = dict(case=case, cpu=cpu, net=net, trace=trace, iterations=iterations,
                   hashes={name: digest(directory / name) for name in ("zsearch.py", "zengine.py")})
    if relaxation:
        payload["relaxation"] = relaxation
    write(raw / f"trace-{label}.json", payload)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path)
    parser.add_argument("scratch", type=Path)
    parser.add_argument("raw", type=Path)
    parser.add_argument("--worker-net", choices=NETS)
    parser.add_argument("--cpu", type=int)
    parser.add_argument("--intervene", action="store_true")
    parser.add_argument("--stockfish", type=Path)
    parser.add_argument("--relaxation", type=int, choices=(0, 1, 2, 3), default=0)
    args = parser.parse_args()
    source, scratch, raw = args.source.resolve(), args.scratch.resolve(), args.raw.resolve()
    if args.worker_net:
        worker(scratch, raw, args.worker_net, args.cpu, args.relaxation)
    else:
        plan = read(raw / "plan.json")
        jobs = (("net4", 0, 0), ("net5a", 2, 0))
        if args.intervene:
            jobs = (("net4", 4, 1), ("net4", 6, 2), ("net4", 8, 3))
        active = []
        for net, cpu, relaxation in jobs:
            assert all(digest(source / net / name) == sha256 for name, sha256 in plan["engines"][net].items())
            target = scratch / f"{net}-{cpu}"
            prepare(source / net, target, relaxation)
            active.append(subprocess.Popen([sys.executable, "-B", __file__, str(source), str(target), str(raw),
                                            "--worker-net", net, "--cpu", str(cpu), "--relaxation", str(relaxation)]))
        for process in active:
            if process.wait():
                raise RuntimeError("Root trace failed")
        if args.intervene and args.stockfish:
            traces = [read(raw / f"trace-net4-relax{mode}.json") for mode in (1, 2, 3)]
            score_with_stockfish(args.stockfish.resolve(), raw, 10, [traces[0]["case"]],
                                 extra_moves=[row["iterations"][-1]["move"] for row in traces],
                                 output_name="trace-intervention-stockfish.json")

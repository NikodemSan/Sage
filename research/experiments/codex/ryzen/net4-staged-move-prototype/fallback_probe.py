"""Audit how often the staged fallback changes the second move to be considered."""

import argparse
from contextlib import ExitStack
import shutil
import subprocess
import sys

from bench import ARMS, CPUS, DEPTH, ROOT, pin, prime, read, sha, write
from prepare import replace_once


def prepare():
    src = ROOT / "engines/candidate"
    target = ROOT / "engines/fallback-probe"
    shutil.copytree(src, target, ignore=shutil.ignore_patterns("__numba_cache__", "__pycache__"))
    path = target / "zsearch.py"
    code = path.read_text(encoding="utf-8")
    code = replace_once(code, "SI_SIZE = 12\n", """SI_FALLBACK, SI_NEW_SECOND = range(12, 14)
SI_SIZE = 14
""")
    code = replace_once(code, """    n = -1

    best = -INF
""", """    eager_second = 0
    if staged:
        pre_n = gen_moves(bd, st, mv, False)
        score_moves(bd, mv, sc, pre_n, tt_move, killers, history, cont, caphist, ply,
                    prev_pt, prev2_pt, counter_move)
        pick_next(bd, mv, sc, pre_n, 0, sbuf)
        if pre_n > 1:
            eager_second = pick_next(bd, mv, sc, pre_n, 1, sbuf)
    n = -1

    best = -INF
""")
    code = replace_once(code, """            m = pick_next(bd, mv, sc, n, i, sbuf)
            move_score = sc[i]
        sc[i] = SC_SKIPPED
""", """            m = pick_next(bd, mv, sc, n, i, sbuf)
            move_score = sc[i]
            if staged and i == 1 and legal == 1:
                sinfo[SI_FALLBACK] += 1
                sinfo[SI_NEW_SECOND] += int(m != eager_second)
        sc[i] = SC_SKIPPED
""")
    path.write_text(code, encoding="utf-8", newline="\n")
    import difflib
    original = (src / "zsearch.py").read_text(encoding="utf-8")
    diff = difflib.unified_diff(original.splitlines(keepends=True), code.splitlines(keepends=True),
                                fromfile="candidate/zsearch.py", tofile="fallback-probe/zsearch.py")
    (ROOT / "fallback-probe.patch").write_text("".join(diff), encoding="utf-8", newline="\n")
    write("fallback-probe-plan.json", dict(
        depth=DEPTH,
        prototype_plan_sha256=sha(ROOT / "plan.json"),
        engines={path.name: sha(path) for path in target.iterdir()},
    ))


def worker(lane, warm):
    import os
    pin(lane)
    for key in tuple(os.environ):
        if key.upper().startswith("SAGE_"):
            del os.environ[key]
    target = ROOT / "engines/fallback-probe"
    os.environ["SAGE_NUMBA_CACHE"] = "1"
    os.environ["NUMBA_CACHE_DIR"] = str(target / "__numba_cache__")
    assert all(sha(target / name) == digest for name, digest in read("fallback-probe-plan.json")["engines"].items())
    sys.path.insert(0, str(target))
    from agent import ENGINE
    if warm:
        return
    records = []
    for index, case in enumerate(read("fixed-cases.json")):
        if index % len(CPUS) != lane:
            continue
        prime(ENGINE, case)
        move, score, depth = ENGINE.search(case["fen"], 60000, 60000, max_depth=DEPTH, allow_rescue=False)
        info = ENGINE.last_info
        assert not info["stats"]["stop"]
        records.append(dict(index=index, move=move, score=score, depth=depth, nodes=info["stats"]["nodes"],
                            iterations=[{k: x[k] for k in ("move", "score_cp", "nodes", "depth")}
                                        for x in info["iterations"]],
                            fallbacks=int(ENGINE.sinfo[12]), changed_second_move=int(ENGINE.sinfo[13])))
    write(f"raw/fallback-probe-{lane}.json", records)


def phase(lanes, warm):
    with ExitStack() as stack:
        jobs = []
        for lane in lanes:
            name = f"fallback-probe-{lane}" + ("-warm" if warm else "")
            log = stack.enter_context((ROOT / f"raw/{name}.log").open("xb"))
            command = [sys.executable, "-B", str(ROOT / "fallback_probe.py"), "worker", str(lane)]
            if warm:
                command.append("--warm")
            jobs.append(subprocess.Popen(command, cwd=ROOT, stdout=log, stderr=subprocess.STDOUT,
                                         creationflags=subprocess.CREATE_NO_WINDOW))
        exitcodes = [job.wait() for job in jobs]
        assert exitcodes == [0] * len(jobs), exitcodes


def summarize():
    audit = []
    for lane in range(len(CPUS)):
        # In repeat 0, candidate is phase 1 on even lanes and phase 0 on odd lanes.
        candidate = read(f"raw/fixed-{1 - lane % 2}-{lane}.json")
        assert candidate["arm"] == ARMS[1]
        audited = read(f"raw/fallback-probe-{lane}.json")
        for original, row in zip(candidate["rows"], audited, strict=True):
            for key in ("index", "move", "score", "depth", "nodes", "iterations"):
                assert original[key] == row[key], (key, original, row)
            audit.append({key: row[key] for key in ("index", "fallbacks", "changed_second_move")})
    counts = {key: sum(row[key] for row in audit) for key in ("fallbacks", "changed_second_move")}
    result = dict(**counts, positions=len(audit), compared_iterations=sum(
        len(row["iterations"]) for lane in range(len(CPUS)) for row in read(f"raw/fallback-probe-{lane}.json")),
                  cases=sorted(audit, key=lambda row: row["index"]))
    write("fallback-summary.json", result)
    print(counts, flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    subs = parser.add_subparsers(dest="command", required=True)
    subs.add_parser("run")
    worker_args = subs.add_parser("worker")
    worker_args.add_argument("lane", type=int)
    worker_args.add_argument("--warm", action="store_true")
    args = parser.parse_args()
    if args.command == "worker":
        worker(args.lane, args.warm)
    else:
        prepare()
        phase((0,), True)
        phase(range(len(CPUS)), False)
        summarize()


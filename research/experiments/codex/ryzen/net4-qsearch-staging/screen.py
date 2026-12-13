"""Count staging opportunities without changing Net 4's move picker."""

import argparse
from contextlib import ExitStack
import ctypes
import difflib
import hashlib
import io
import json
import os
from pathlib import Path
import shutil
import statistics
import subprocess
import sys
from zipfile import ZipFile


ROOT = Path(__file__).resolve().parent
PIN = "5df4e2f5bfe9abeb8fe37f190eafb56ff0614f38"
NET = "e828d392dd77208ca1d5da81e8dfead9183acd71e94d1537035eb12f53f865e6"
CPUS = (0, 2, 4, 6, 8, 10)
DEPTH = 16
COUNTERS = (
    "qnodes", "q_tt_bounds", "q_stand_pat_cuts", "q_evasion_lists", "q_tactical_lists",
    "q_tactical_candidates", "q_empty_tactical_lists", "q_pawn_keys", "main_pawn_keys",
    "q_null_lists", "q_first_cached_capture", "q_cached_capture_attempts", "q_legal_cached_capture",
    "q_cutoffs", "q_other_candidates", "q_single_candidate_cutoffs",
    "q_cutoffs_wide", "q_other_candidates_wide", "q_special_capture_cutoffs", "q_played_moves",
    "main_played_moves",
)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(name):
    return json.loads((ROOT / name).read_bytes())


def write(name, data):
    output = ROOT / name
    temporary = output.with_suffix(".tmp")
    temporary.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    temporary.replace(output)


def replace(source, before, after):
    assert source.count(before) == 1, before
    return source.replace(before, after)


def instrument(source):
    declarations = "\n".join(f"P_{name.upper()} = {index}" for index, name in enumerate(COUNTERS, 12))
    source = replace(source, "SI_SIZE = 12\n", f"{declarations}\nSI_SIZE = {12 + len(COUNTERS)}\n")
    start, end = source.index("def qsearch("), source.index("def negamax(")
    q = source[start:end]
    for before, insertion in (
        ("    sinfo[SI_NODES] += 1\n", "    sinfo[P_QNODES] += 1\n"),
        ("                return tt_score\n", "                sinfo[P_Q_TT_BOUNDS] += 1\n"),
        ("        n = gen_moves(bd, st, mv, False)\n", "        sinfo[P_Q_EVASION_LISTS] += 1\n"),
        ("        stand = corrected(corr, side, pawn_key(bd), raw)\n", "        sinfo[P_Q_PAWN_KEYS] += 1\n"),
    ):
        q = replace(q, before, insertion + before)
    q = replace(q, "        if stand >= beta:\n", "        if stand >= beta:\n            sinfo[P_Q_STAND_PAT_CUTS] += 1\n")
    q = replace(q, "        n = gen_moves(bd, st, mv, True)\n", """        n = gen_moves(bd, st, mv, True)
        sinfo[P_Q_TACTICAL_LISTS] += 1
        sinfo[P_Q_TACTICAL_CANDIDATES] += n
        sinfo[P_Q_EMPTY_TACTICAL_LISTS] += n == 0
        sinfo[P_Q_NULL_LISTS] += not pv_node
""")
    q = replace(q, "        m = pick_next(bd, mv, sc, n, i, sbuf)\n", """        m = pick_next(bd, mv, sc, n, i, sbuf)
        cached_capture = not incheck and i == 0 and m == tt_move and (m & F_CAPTURE) != 0
        ordinary_capture = cached_capture and (m & (F_EP | M_PROMO)) == 0
        eligible = ordinary_capture and not pv_node
        sinfo[P_Q_FIRST_CACHED_CAPTURE] += eligible
""")
    q = replace(q, "        if mode >= 1:\n", "        sinfo[P_Q_CACHED_CAPTURE_ATTEMPTS] += eligible\n        if mode >= 1:\n")
    q = replace(q, "        legal += 1\n", """        legal += 1
        sinfo[P_Q_PLAYED_MOVES] += 1
        sinfo[P_Q_LEGAL_CACHED_CAPTURE] += eligible
""")
    q = replace(q, "                if alpha >= beta:\n", """                if alpha >= beta:
                    if eligible:
                        sinfo[P_Q_CUTOFFS] += 1
                        sinfo[P_Q_OTHER_CANDIDATES] += n - 1
                        sinfo[P_Q_SINGLE_CANDIDATE_CUTOFFS] += n == 1
                    elif ordinary_capture:
                        sinfo[P_Q_CUTOFFS_WIDE] += 1
                        sinfo[P_Q_OTHER_CANDIDATES_WIDE] += n - 1
                    elif cached_capture:
                        sinfo[P_Q_SPECIAL_CAPTURE_CUTOFFS] += 1
""")
    main = replace(source[end:], "        pkey = pawn_key(bd)\n", "        sinfo[P_MAIN_PAWN_KEYS] += 1\n        pkey = pawn_key(bd)\n")
    main = replace(main, "        legal += 1\n        sc[i] = SC_TRIED\n", "        legal += 1\n        sinfo[P_MAIN_PLAYED_MOVES] += 1\n        sc[i] = SC_TRIED\n")
    return source[:start] + q + main


def prepare(repo, cases, control):
    source = ROOT / "engine"
    source.mkdir()
    (ROOT / "raw").mkdir()
    shutil.copyfile(cases, ROOT / "cases.json")
    blob = subprocess.check_output(["git", "-C", str(repo), "archive", "--format=zip", PIN, "sage_epyc"])
    with ZipFile(io.BytesIO(blob)) as archive:
        for name in archive.namelist():
            path = Path(name)
            if len(path.parts) == 2 and path.suffix in (".py", ".npz"):
                (source / path.name).write_bytes(archive.read(name))
    assert sha(source / "weights.npz") == NET
    before = (source / "zsearch.py").read_text(encoding="utf-8")
    after = instrument(before)
    (source / "zsearch.py").write_text(after, encoding="utf-8", newline="\n")
    patch = difflib.unified_diff(before.splitlines(keepends=True), after.splitlines(keepends=True),
                                fromfile="a/sage_epyc/zsearch.py", tofile="b/sage_epyc/zsearch.py")
    (ROOT / "probe.patch").write_text("".join(patch), encoding="utf-8", newline="\n")
    control_plan = json.loads((control / "plan.json").read_bytes())
    assert control_plan["source"] == PIN and control_plan["weights_sha256"] == NET
    assert control_plan["fixed_depth"] == DEPTH and control_plan["tt_mib"] == 128
    assert control_plan["fixed_cases_sha256"] == sha(ROOT / "cases.json")
    clean = []
    for lane in range(len(CPUS)):
        prior = json.loads((control / "raw" / f"fixed-{lane % 2}-{lane}.json").read_bytes())
        assert prior["arm"] == "pin" and prior["cpu"] == CPUS[lane]
        assert prior["plan_sha256"] == sha(control / "plan.json")
        clean.extend(prior["rows"])
    write("control.json", sorted(clean, key=lambda row: row["index"]))
    write("plan.json", dict(source=PIN, weights_sha256=NET, depth=DEPTH, tt_mib=128, cpus=CPUS,
                            threads=1, prime_depth=8, prime_own_turns=3, allow_rescue=False,
                            cases_sha256=sha(ROOT / "cases.json"), control_sha256=sha(ROOT / "control.json"),
                            engine_sha256={path.name: sha(path) for path in source.iterdir()},
                            gate="Consider a qsearch staging build only if the conservative path can skip lists "
                                 "at a median of at least 5% of all counted nodes and at least 10% of "
                                 "non-check qsearch lists across the ordinary positions. Coverage alone "
                                 "does not establish a latency or Elo gain."))


def worker(lane, warm):
    if not ctypes.windll.kernel32.SetProcessAffinityMask(ctypes.c_void_p(-1), ctypes.c_size_t(1 << CPUS[lane])):
        raise ctypes.WinError()
    for key in tuple(os.environ):
        if key.upper().startswith("SAGE_"):
            del os.environ[key]
    engine = ROOT / "engine"
    os.environ["SAGE_NUMBA_CACHE"] = "1"
    os.environ["NUMBA_CACHE_DIR"] = str(engine / "__numba_cache__")
    plan = read("plan.json")
    assert all(sha(engine / name) == digest for name, digest in plan["engine_sha256"].items())
    sys.path.insert(0, str(engine))
    from agent import ENGINE
    if warm:
        return
    import chess
    import numba
    import numpy

    assert sha(ROOT / "cases.json") == plan["cases_sha256"]
    rows = []
    for index, case in enumerate(read("cases.json")):
        if index % len(CPUS) != lane:
            continue
        ENGINE.new_game()
        ENGINE.sinfo[:] = 0
        ENGINE.last_move = 0
        side = case["fen"].split()[1]
        for step, fen in enumerate(case["prefix"]):
            if fen.split()[1] == side and len(case["prefix"]) - step <= 6:
                ENGINE.search(fen, 60000, 60000, max_depth=8, allow_rescue=False)
                assert not ENGINE.last_info["stats"]["stop"]
            else:
                ENGINE.set_position(fen)
        move, score, depth = ENGINE.search(case["fen"], 60000, 60000, max_depth=DEPTH, allow_rescue=False)
        info = ENGINE.last_info
        assert not info["stats"]["stop"] and depth == DEPTH
        assert chess.Move.from_uci(move) in chess.Board(case["fen"]).legal_moves
        rows.append(dict(index=index, move=move, score=score, depth=depth, nodes=info["stats"]["nodes"],
                         iterations=[{k: x[k] for k in ("move", "score_cp", "nodes", "depth")}
                                     for x in info["iterations"]],
                         counters=dict(zip(COUNTERS, map(int, ENGINE.sinfo[12:]), strict=True))))
    write(f"raw/lane-{lane}.json", dict(cpu=CPUS[lane], plan_sha256=sha(ROOT / "plan.json"),
                                       versions=dict(python=sys.version, numba=numba.__version__,
                                                     numpy=numpy.__version__, chess=chess.__version__), rows=rows))


def phase(lanes, warm):
    with ExitStack() as stack:
        workers = []
        for lane in lanes:
            label = "warm" if warm else f"lane-{lane}"
            log = stack.enter_context((ROOT / f"raw/{label}.log").open("xb"))
            command = [sys.executable, "-B", str(ROOT / "screen.py"), "worker", str(lane)]
            if warm:
                command.append("--warm")
            workers.append(subprocess.Popen(command, cwd=ROOT, stdout=log, stderr=subprocess.STDOUT,
                                            creationflags=subprocess.CREATE_NO_WINDOW))
        print(f"Started {'warm import' if warm else 'fixed-depth probe'} on {len(workers)} lane(s)", flush=True)
        exitcodes = [job.wait() for job in workers]
        assert exitcodes == [0] * len(workers), exitcodes


def summarize():
    plan = read("plan.json")
    assert sha(ROOT / "control.json") == plan["control_sha256"]
    cases = read("cases.json")
    rows = []
    for lane, cpu in enumerate(CPUS):
        result = read(f"raw/lane-{lane}.json")
        assert result["cpu"] == cpu and result["plan_sha256"] == sha(ROOT / "plan.json")
        assert all(row["index"] % len(CPUS) == lane for row in result["rows"])
        rows.extend(result["rows"])
    rows.sort(key=lambda row: row["index"])
    iterations = 0
    for index, (case, old, new) in enumerate(zip(cases, read("control.json"), rows, strict=True)):
        assert old["index"] == new["index"] == index
        for key in ("move", "score", "depth", "nodes", "iterations"):
            assert old[key] == new[key], (index, key)
        n = new["counters"]
        assert n["q_cutoffs"] <= n["q_legal_cached_capture"] <= n["q_cached_capture_attempts"]
        assert n["q_cached_capture_attempts"] <= n["q_first_cached_capture"] <= n["q_null_lists"]
        assert n["q_null_lists"] <= n["q_tactical_lists"] <= n["qnodes"] <= new["nodes"]
        assert n["q_stand_pat_cuts"] + n["q_tactical_lists"] == n["q_pawn_keys"]
        ratios = dict(cutoffs_per_node=n["q_cutoffs"] / new["nodes"],
                      cutoffs_per_tactical_list=n["q_cutoffs"] / n["q_tactical_lists"],
                      cutoffs_per_null_list=n["q_cutoffs"] / n["q_null_lists"],
                      other_per_candidate=n["q_other_candidates"] / n["q_tactical_candidates"],
                      pawn_keys_per_node=(n["q_pawn_keys"] + n["main_pawn_keys"]) / new["nodes"])
        new.update(group=case["group"], game=case["game"], ratios=ratios)
        iterations += len(new["iterations"])
    groups = {}
    for group in ("ordinary", "saved_loss"):
        sample = [row for row in rows if row["group"] == group]
        groups[group] = dict(positions=len(sample), nodes=sum(row["nodes"] for row in sample),
                             counts={key: sum(row["counters"][key] for row in sample) for key in COUNTERS},
                             medians={key: statistics.median(row["ratios"][key] for row in sample)
                                      for key in sample[0]["ratios"]})
    write("summary.json", dict(matched_iterations=iterations, groups=groups, cases=rows))
    print(json.dumps(groups, indent=2), flush=True)


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    commands = cli.add_subparsers(dest="command", required=True)
    arguments = commands.add_parser("prepare")
    for flag in ("repo", "cases", "control"):
        arguments.add_argument(flag, type=Path)
    worker_cli = commands.add_parser("worker")
    worker_cli.add_argument("lane", type=int)
    worker_cli.add_argument("--warm", action="store_true")
    commands.add_parser("run")
    commands.add_parser("summarize")
    args = cli.parse_args()
    if args.command == "prepare":
        prepare(args.repo, args.cases, args.control)
    elif args.command == "worker":
        worker(args.lane, args.warm)
    elif args.command == "run":
        phase((0,), True)
        phase(range(len(CPUS)), False)
    else:
        summarize()

"""Measure Sage's ranking when it searches the competing root moves separately."""

import argparse
from concurrent.futures import ProcessPoolExecutor
import os
from pathlib import Path
import shutil
import sys

from probe import CPUS, NETS, choices, digest, pin, read, sage_choice, write
from summarize import summarize


def substitute(text, old, new):
    assert text.count(old) == 1, old
    return text.replace(old, new)


def prepare(source, scratch, raw):
    scratch.mkdir()
    plan = read(raw / "plan.json")
    selected = summarize(raw)["groups"]["all"]
    persistent = selected["severe_cases"]["net4_d18"]
    repaired = max(selected["comparisons"]["net4_d12_to_net4_d18"]["details"],
                   key=lambda row: min(row["delta_cp"].values()))["case"]
    assert repaired not in persistent
    oracle = {row["case"]: row for path in sorted(raw.glob("oracle-cpu*.json")) for row in read(path)["rows"]}
    inputs = [dict(case=i, reason="persistent" if i in persistent else "repaired_control",
                   move=oracle[i]["candidates"]["22"][0]["pv"][0]) for i in [*persistent, repaired]]
    hashes = {}
    for net in NETS:
        assert all(digest(source / net / filename) == expected for filename, expected in plan["engines"][net].items())
        target = scratch / net
        shutil.copytree(source / net, target)
        search, driver = target / "zsearch.py", target / "zengine.py"
        modified = substitute(search.read_text(encoding="utf-8"), "SI_SIZE = 12", "SI_FORCE_ROOT = 12\nSI_SIZE = 13")
        modified = substitute(modified, "        if m == excluded:\n            continue\n",
                              "        if m == excluded or (is_root and sinfo[SI_FORCE_ROOT] and m != sinfo[SI_FORCE_ROOT]):\n"
                              "            continue\n")
        search.write_text(modified, encoding="utf-8", newline="\n")
        modified = substitute(driver.read_text(encoding="utf-8"), "allow_rescue: bool = True) -> tuple[str, int, int]:",
                              'allow_rescue: bool = True, force_root: str = "") -> tuple[str, int, int]:')
        modified = substitute(modified, "        best_move = legal[0]\n        prev_best = 0\n",
                              "        if force_root:\n"
                              "            self.sinfo[zs.SI_FORCE_ROOT], = (m for m in legal if zb.move_to_uci(m) == force_root)\n"
                              "        best_move = legal[0]\n        prev_best = 0\n")
        driver.write_text(modified, encoding="utf-8", newline="\n")
        hashes[net] = {name: digest(target / name) for name in plan["engines"][net]}
    write(raw / "forced-plan.json", dict(cases=inputs, hashes=hashes, original_plan_sha256=digest(raw / "plan.json")))


def worker(scratch, raw, net, cpu, selected):
    pin(cpu)
    for key in tuple(os.environ):
        if key.upper().startswith("SAGE_"):
            del os.environ[key]
    for key in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "NUMBA_NUM_THREADS"):
        os.environ[key] = "1"
    os.environ["SAGE_NUMBA_CACHE"] = "0"
    plan = read(raw / "forced-plan.json")
    cases = read(raw / "cases.json")
    original = choices(raw)[net]
    assert all(digest(scratch / net / name) == expected for name, expected in plan["hashes"][net].items())
    sys.path.insert(0, str(scratch / net))
    from agent import ENGINE as engine

    def search(fen, move=""):
        engine.new_game()
        engine.sinfo[:] = 0
        engine.last_move = 0
        actual, _, reached = engine.search(fen, 60000, 60000, max_depth=18, allow_rescue=False, force_root=move)
        assert reached == 18 and not engine.last_info["stats"]["stop"]
        assert not move or actual == move
        return [{k: v for k, v in it.items() if k != "ms"} for it in engine.last_info["iterations"]]

    results = []
    for selected_case in selected:
        index = selected_case["case"]
        fen = cases[index]["fen"]
        control = search(fen)
        assert control == original[index]["iterations"], (net, index)
        actual = sage_choice(original[index], 18)["move"]
        target = selected_case["move"]
        forced = {move: search(fen, move) for move in dict.fromkeys((actual, target))}
        results.append(dict(case=index, control=control, forced=forced, actual=actual, reference=target))
    write(raw / f"forced-{net}-{cpu}.json", dict(cpu=cpu, net=net, results=results,
                                                plan_sha256=digest(raw / "forced-plan.json")))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path)
    parser.add_argument("scratch", type=Path)
    parser.add_argument("raw", type=Path)
    args = parser.parse_args()
    source, scratch, raw = args.source.resolve(), args.scratch.resolve(), args.raw.resolve()
    prepare(source, scratch, raw)
    cases = read(raw / "forced-plan.json")["cases"]
    with ProcessPoolExecutor(max_workers=len(CPUS)) as pool:
        jobs = [pool.submit(worker, scratch, raw, net, cpu, cases[j % 3::3])
                for j, (net, cpu) in enumerate(zip(("net4",) * 3 + ("net5a",) * 3, CPUS, strict=True))]
        for job in jobs:
            job.result()

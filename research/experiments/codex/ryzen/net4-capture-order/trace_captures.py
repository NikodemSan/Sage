"""Trace root captures and grade the observed Sage choices."""
import argparse
from concurrent.futures import ProcessPoolExecutor
import contextlib
import difflib
import io
from pathlib import Path
import shutil

from nominate import CPUS, ROOT, STOCKFISH, clean_environment, cpu_pin, digest, oracle_score, read, write


DEPTH = 18
TRACE_FIELDS = ("depth", "code", "rank", "stage", "child_depth", "full_depth", "alpha", "beta",
                "score", "move_score", "tt_move", "child_cut")


def substitute(text, marker, insert):
    assert text.count(marker) == 1, marker
    return text.replace(marker, insert)


def trace_source():
    source = ROOT / "engine-pin"
    target = ROOT / "engine-trace"
    target.mkdir()
    for name, expected in read("plan.json")["engine"].items():
        assert digest(source / name) == expected
        shutil.copy2(source / name, target / name)
    patches = []
    for name in ("zsearch.py", "zengine.py"):
        path = target / name
        original = path.read_text(encoding="utf-8")
        if name == "zsearch.py":
            text = substitute(original, "SI_SIZE = 12",
                              "SI_TRACE_FIRST, SI_TRACE_SECOND = 12, 13\nSI_SIZE = 14")
            marker = "            if sinfo[SI_STOP] or score <= alpha:\n                break\n"
            text = substitute(text, marker, """            if is_root and excluded == 0 and (m == sinfo[SI_TRACE_FIRST] or m == sinfo[SI_TRACE_SECOND]):
                print("edge", depth, m, legal, stage, c_depth, new_depth, alpha, beta, score, move_score, tt_move, int(c_cut))
""" + marker)
        else:
            text = substitute(original, "allow_rescue: bool = True) -> tuple[str, int, int]:",
                              "allow_rescue: bool = True, trace_root: tuple = ()) -> tuple[str, int, int]:")
            marker = "        best_move = legal[0]\n        prev_best = 0\n"
            text = substitute(text, marker, """        if trace_root:
            codes = {zb.move_to_uci(m): m for m in legal}
            self.sinfo[zs.SI_TRACE_FIRST] = codes[trace_root[0]]
            if len(trace_root) == 2:
                self.sinfo[zs.SI_TRACE_SECOND] = codes[trace_root[1]]
""" + marker)
            marker = "            while True:\n                self.sinfo[zs.SI_ROOT_BEST] = 0"
            text = substitute(text, marker, """            while True:
                if trace_root:
                    print("start", depth, alpha, beta)
                self.sinfo[zs.SI_ROOT_BEST] = 0""")
            marker = "                if self.sinfo[zs.SI_STOP]:\n                    break"
            text = substitute(text, marker, """                if trace_root:
                    print("end", score, int(self.sinfo[zs.SI_STOP]))
""" + marker)
        path.write_text(text, encoding="utf-8", newline="\n")
        patches.extend(difflib.unified_diff(original.splitlines(keepends=True), text.splitlines(keepends=True),
                                            "a/sage_epyc/" + name, "b/sage_epyc/" + name))
    (ROOT / "instrumentation.patch").write_text("".join(patches), encoding="utf-8", newline="\n")
    files = {p.name: digest(p) for p in sorted(target.iterdir())}
    write("trace-source.json", {"engine": files, "initial_plan": digest(ROOT / "plan.json")})


def selected():
    return [case for case in read("classification.json")
            if any(record["capture"] for record in case["nominations"].values())]


def allocation(cases, lane):
    return cases[lane::len(CPUS)]


def parse(buffer, targets):
    passes = []
    for line in buffer.getvalue().splitlines():
        event, *values = line.split()
        value = list(map(int, values))
        if event == "start":
            depth, alpha, beta = value
            passes.append(dict(iteration=depth, root_alpha=alpha, root_beta=beta, edges=[]))
        elif event == "end":
            assert "result" not in passes[-1]
            passes[-1]["result"], passes[-1]["stop"] = value
        else:
            assert event == "edge"
            record = dict(zip(TRACE_FIELDS, value, strict=True))
            record["move"] = targets[record["code"]]
            passes[-1]["edges"].append(record)
    assert all(p["stop"] == 0 for p in passes)
    return passes


def search_lane(label, lane):
    cpu_pin(CPUS[lane])
    directory = ROOT / f"engine-{label}"
    hashes = read("trace-source.json")["engine"] if label == "trace" else read("plan.json")["engine"]
    assert all(digest(directory / name) == expected for name, expected in hashes.items())
    clean_environment(directory)
    from agent import ENGINE as engine
    import numba
    import numpy as np
    import zsearch
    import platform

    cases = allocation(selected(), lane)
    results = []
    for case in cases:
        engine.new_game()
        engine.sinfo[:] = 0
        engine.last_move = 0
        targets = {r["code"]: uci for uci, r in case["nominations"].items() if r["capture"]}
        context = {"trace_root": tuple(targets.values())} if label == "trace" else {}
        buffer = io.StringIO()
        with contextlib.redirect_stdout(buffer):
            move, score, depth = engine.search(case["fen"], 60000, 60000, max_depth=DEPTH,
                                               allow_rescue=False, **context)
        assert not engine.last_info["stats"]["stop"] and not engine.last_info["fallback"]
        assert depth == DEPTH or abs(score) > zsearch.MATE_BOUND
        iterations = [{k: v for k, v in it.items() if k != "ms"} for it in engine.last_info["iterations"]]
        results.append(dict(game=case["game"], move=move, score=score, depth=depth, iterations=iterations,
                            total_nodes=engine.last_info["stats"]["nodes"],
                            passes=parse(buffer, targets) if context else None))
    write(f"raw/{label}-{lane}.json", dict(
        lane=lane, cpu=CPUS[lane], rows=results, hashes=hashes,
        versions=dict(python=platform.python_version(), numpy=np.__version__, numba=numba.__version__)))


def run_parallel(action, *args):
    with ProcessPoolExecutor(max_workers=len(CPUS)) as pool:
        jobs = [pool.submit(action, *args, lane) for lane in range(len(CPUS))]
        for job in jobs:
            job.result()


def traces():
    records = {label: {r["game"]: r for lane in range(len(CPUS)) for r in read(f"raw/{label}-{lane}.json")["rows"]}
               for label in ("trace", "pin")}
    assert records["trace"].keys() == records["pin"].keys() == {case["game"] for case in selected()}
    for game, record in records["trace"].items():
        pin = records["pin"][game]
        assert all(record[k] == pin[k] for k in pin if k != "passes"), (game, record, pin)
    return records["trace"]


def grade_lane(exe, lane):
    import chess
    import chess.engine

    cpu_pin(CPUS[lane])
    records = traces()
    cases = allocation(selected(), lane)
    output = {}
    with chess.engine.SimpleEngine.popen_uci(str(exe), cwd=exe.parent, timeout=90) as engine:
        engine.configure({"Threads": 1, "Hash": 64})
        for case in cases:
            board = chess.Board(case["fen"])
            chosen = records[case["game"]]["move"]
            candidates = {uci for uci, record in case["nominations"].items() if record["capture"]}
            if not candidates - {chosen}:
                continue
            output[case["game"]] = {move: {d: oracle_score(engine, board, d, move) for d in (20, 22)}
                                   for move in sorted(candidates | {chosen})}
    write(f"raw/grades-{lane}.json", output)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=("prepare", "search", "grade"))
    parser.add_argument("path", nargs="?", type=Path)
    args = parser.parse_args()
    if args.action == "prepare":
        trace_source()
    elif args.action == "search":
        run_parallel(search_lane, "pin")
        print("Clean D18 pin complete", flush=True)
        run_parallel(search_lane, "trace")
        print(f"Trace exactly matched the clean pin in {len(traces())} positions", flush=True)
    else:
        exe = args.path.resolve()
        assert digest(exe) == STOCKFISH
        run_parallel(grade_lane, exe)


if __name__ == "__main__":
    main()

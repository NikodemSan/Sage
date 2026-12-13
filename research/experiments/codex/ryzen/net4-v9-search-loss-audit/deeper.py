"""Check the apparent 14.Rf6 perpetual and its effect on the root grading."""

from concurrent.futures import ThreadPoolExecutor
import subprocess
import sys

from nominate import CPUS, ORACLE_SHA, ROOT, STOCKFISH, chess, oracle_search, pin, read, sha, write


def plan():
    p = read(ROOT / "continuations-plan.json")
    a1b1 = p["prefix"][:2]
    ng5 = p["prefix"]
    qh5 = [*ng5, "e7g5", "d1h5"]
    bh6 = [*qh5, "g5h6"]
    selected = [("root-sacrifice", a1b1, "d3h7"), ("root-quiet", a1b1, "d3e2"),
                ("after-Qh5", qh5, None), ("Rf6", bh6, "f1f6"),
                ("after-Kg6", [*ng5, "h7g6"], None), ("after-Ng5", ng5, None)]
    assert sha(STOCKFISH) == ORACLE_SHA
    write(ROOT / "deeper-plan.json", dict(history_root=p["history_root"], jobs=selected, cpus=CPUS, depths=[24, 26],
                                         stockfish_sha256=ORACLE_SHA, threads=1, hash_mib=64,
                                         bridge_sha256=sha(ROOT / "raw" / "bridge.json"),
                                         harness_sha256=sha(ROOT / "deeper.py")))


def worker(lane):
    p = read(ROOT / "deeper-plan.json")
    assert sha(STOCKFISH) == p["stockfish_sha256"] and sha(ROOT / "deeper.py") == p["harness_sha256"]
    cpu = p["cpus"][lane]
    pin(cpu)
    label, prefix, force_move = p["jobs"][lane]
    board = chess.Board(p["history_root"])
    for move in prefix:
        board.push_uci(move)
    force = chess.Move.from_uci(force_move) if force_move else None
    result = dict(label=label, fen=board.fen(), cpu=cpu, plan_sha256=sha(ROOT / "deeper-plan.json"), grades={})
    with chess.engine.SimpleEngine.popen_uci(str(STOCKFISH), cwd=STOCKFISH.parent, timeout=150) as sf:
        sf.configure({"Threads": p["threads"], "Hash": p["hash_mib"]})
        for depth in p["depths"]:
            grade = oracle_search(sf, board, chess.engine.Limit(depth=depth), force)
            assert grade["depth"] == depth and not grade["bounded"]
            grade["cp_black"] = grade["cp"] if board.turn == chess.BLACK else -grade["cp"]
            print(label, depth, grade["move"], grade["cp_black"], grade["nodes"], flush=True)
            result["grades"][depth] = grade
    write(ROOT / "raw" / f"deep-{lane}.json", result)


if __name__ == "__main__":
    if len(sys.argv) == 2:
        worker(int(sys.argv[1]))
    else:
        plan()

        def launch(lane):
            with (ROOT / "raw" / f"deep-{lane}.log").open("xb") as log:
                subprocess.run([sys.executable, "-B", str(ROOT / "deeper.py"), str(lane)], cwd=ROOT,
                               stdout=log, stderr=log, check=True, creationflags=subprocess.CREATE_NO_WINDOW)

        with ThreadPoolExecutor(max_workers=len(CPUS)) as pool:
            list(pool.map(launch, range(len(CPUS))))

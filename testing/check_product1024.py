"""Compare a clean Product 1024 import and searches with the retained Ryzen traces."""
import argparse
import json
import os
from pathlib import Path
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
from package_engine import ROOT, check, payload

FIXTURES = Path(__file__).with_name("product1024-fixtures.json")


def run(root):
    root = root.resolve()
    for key in tuple(os.environ):
        if key.startswith(("NUMBA_", "SAGE_")):
            del os.environ[key]
    os.environ["SAGE_NUMBA_CACHE"] = "0"
    sys.path.insert(0, str(root))
    start = time.perf_counter()
    import agent
    elapsed = time.perf_counter() - start
    import chess
    import llvmlite
    import numba
    import numpy

    payload(root)
    for name in ("agent", "zsearch", "zengine", "zboard", "zeval", "zpaired", "sl_spec"):
        check(Path(sys.modules[name].__file__).resolve() == root / (name + ".py"), name)
    data = json.loads(FIXTURES.read_bytes())
    e = agent.ENGINE
    check(agent.WEIGHTS == data["weight"] and e.w1.shape == (6145, 1024), "Unexpected network")
    check(agent.TB is not None and e.tt.nbytes == 128 * 1024 ** 2, "Tables missing")
    check(e.w2.dtype == numpy.int16 and e.w2.shape == (8224,), "Packed head missing")
    check(hasattr(sys.modules["zsearch"], "WORK_DTYPE"), "Compact search missing")
    fixtures = data["fixtures"]
    check(len(fixtures) == len({x["id"] for x in fixtures}) == 24, "Incorrect fixture list")
    nodes = 0
    iterations = 0
    for case in fixtures:
        e.new_game()
        board = chess.Board()
        for uci in case["history"]:
            e.set_position(board.fen())
            board.push_uci(uci)
        check(board.fen() == case["fen"], "Invalid fixture")
        result = e.search(board.fen(), 1000000, 1000000, max_depth=12, allow_rescue=False)
        board.parse_uci(result[0])
        check(not e.last_info["stats"]["stop"], "Unexpected search stop")
        trace = [{k: v for k, v in it.items() if k != "ms"} for it in e.last_info["iterations"]]
        count = e.last_info["stats"]["nodes"]
        actual = dict(i=case["id"], result=list(result), it=trace, nodes=count)
        check(actual == case["expected"], f"Trace mismatch at fixture {case['id']}")
        nodes += count
        iterations += len(trace)
    e.new_game()
    board = chess.Board(fixtures[0]["fen"])
    start = time.perf_counter()
    move = agent.get_move(board.fen(), 3000)
    seconds = time.perf_counter() - start
    check(board.parse_uci(move) and not e.last_info.get("fallback") and seconds < 3, "Public API failed")
    e.new_game()
    end = chess.Board("7k/8/8/8/8/2K5/8/R7 w - - 0 1")
    tb_move = agent.get_move(end.fen(), 3000)
    check(end.parse_uci(tb_move) and e.last_info.get("tablebase"), "Syzygy probe failed")
    print(json.dumps(dict(python=sys.version.split()[0], numpy=numpy.__version__, numba=numba.__version__,
                          llvmlite=llvmlite.__version__, chess=chess.__version__, sha256=agent.WEIGHTS,
                          avx2=bool(sys.modules["zpaired"].AVX2), import_seconds=elapsed,
                          nodes=nodes, iterations=iterations, histories=len(fixtures),
                          searched=move, seconds=seconds, tablebase=tb_move), sort_keys=True))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("engine", type=Path, nargs="?", default=ROOT)
    run(parser.parse_args().engine)

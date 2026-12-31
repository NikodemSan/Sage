"""Check a clean Sage 6.5 import, its settings and its searches against stored traces.

  python -B testing/check_sage65.py                        check this checkout
  python -B testing/check_sage65.py --write PLAYER_DIR     rebuild the traces from a player folder

The traces were written on 64-bit ARM. Matching them on x86 shows both vector paths give the same search.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
from package_engine import ROOT, check, payload

HISTORIES = Path(__file__).with_name("product1024-fixtures.json")
TRACES = Path(__file__).with_name("sage65-fixtures.json")


def load(root):
    for key in tuple(os.environ):
        if key.startswith(("NUMBA_", "SAGE_")):
            del os.environ[key]
    os.environ["SAGE_NUMBA_CACHE"] = "0"
    sys.path.insert(0, str(root))
    start = time.perf_counter()
    import agent
    return agent, time.perf_counter() - start


def settings_match(root=ROOT):
    """params.json reached the compiled search."""
    import zsearch
    return all(getattr(zsearch, k) == v for k, v in json.loads((root / "params.json").read_bytes()).items())


def traces(agent):
    import chess
    e = agent.ENGINE
    for case in json.loads(HISTORIES.read_bytes())["fixtures"]:
        e.new_game()
        board = chess.Board()
        for uci in case["history"]:
            e.set_position(board.fen())
            board.push_uci(uci)
        check(board.fen() == case["fen"], "Invalid fixture")
        result = e.search(board.fen(), 1000000, 1000000, max_depth=12, allow_rescue=False)
        board.parse_uci(result[0])
        check(not e.last_info["stats"]["stop"], "Unexpected search stop")
        yield dict(i=case["id"], result=list(result), nodes=e.last_info["stats"]["nodes"],
                   it=[{k: v for k, v in it.items() if k != "ms"} for it in e.last_info["iterations"]])


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--write", type=Path)
    reference = parser.parse_args().write
    root = (reference or ROOT).resolve()
    agent, elapsed = load(root)
    e = agent.ENGINE
    check(e.w1.shape == (8833, 1024) and settings_match() and agent.TB is not None and e.tt.nbytes == 128 * 1024 ** 2, "Unexpected setup or settings")
    if reference:
        sources = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(root.glob("*.py"))}
        rows = json.loads(json.dumps(list(traces(agent))))
        TRACES.write_text(json.dumps(dict(weight=agent.WEIGHTS, reference_sha256=sources, fixtures=rows), sort_keys=True) + "\n")
        print(f"wrote {len(rows)} traces")
        return
    payload(root)
    data = json.loads(TRACES.read_bytes())
    check(agent.WEIGHTS == data["weight"], "Unexpected network")
    rows = json.loads(json.dumps(list(traces(agent))))
    check(len(rows) == len(data["fixtures"]) == 24, "Incorrect fixture list")
    for actual, expected in zip(rows, data["fixtures"]):
        check(actual == expected, f"Trace mismatch at fixture {expected['i']}")
    import chess
    e.new_game()
    start = time.perf_counter()
    board = chess.Board()
    move = agent.get_move(board.fen(), 3000)
    seconds = time.perf_counter() - start
    check(board.parse_uci(move) and not e.last_info.get("fallback") and seconds < 3, "Public API failed")
    e.new_game()
    end = chess.Board("7k/8/8/8/8/2K5/8/R7 w - - 0 1")
    table = agent.get_move(end.fen(), 3000)
    check(end.parse_uci(table) and e.last_info.get("tablebase"), "Syzygy probe failed")
    print(json.dumps(dict(import_seconds=round(elapsed, 2), histories=len(rows), nodes=sum(r["nodes"] for r in rows),
                          avx2=bool(sys.modules["zpaired"].AVX2),
                          vnni=bool(sys.modules["zdense"].VNNI), tablebase=table), sort_keys=True))


if __name__ == "__main__":
    main()

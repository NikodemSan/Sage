"""Restore comparison engines and reuse the prior pinned Sage fixed-depth harness."""

import argparse
from io import BytesIO
from pathlib import Path
import shutil
import subprocess
from zipfile import ZipFile

BASE = "5df4e2f5bfe9abeb8fe37f190eafb56ff0614f38"
HARNESS = "12b143725a8b1acacd49faffd251a9a90bae7a26"
CONTROLLER = "research/experiments/codex/terminal-scoring/optimization/paired_timing.py"

HISTORIES = {
    "history-queen-cycle": (
        "7k/8/7Q/8/8/8/8/K7 b - - 0 1",
        "h8g8 h6g6 g8h8 g6h6 h8g8",
    ),
    "history-rook-40": (
        "8/2r3pk/1p1R3p/pP6/P7/5K1P/6P1/8 w - - 0 1",
        "f3f4 c7c6 d6d7 c6c3 d7d6 c3c1 d6f6 c1e1 f6f5 e1e7 f5f8 e7e2 f8a8 e2c2 "
        "f4g4 c2a2 g4f4 a2b2 f4g3 b2b1 g3h4 b1h1 a8a7 h1a1 a7b7 a1a3 b7a7 a3a1 "
        "a7a8 a1a3 a8g8 a3b3 g8a8 b3c3 a8g8 c3c7 h4g4 c7c8 g4h5 c8d8",
    ),
    "history-middlegame-26": (
        "r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1",
        "f3f4 f6h7 f4g5 e7f8 d2e3 a6c4 e2g4 c4a6 g5h4 b6c8 g4e2 f8c5 e3g5 g7f6 "
        "e2g4 c5b6 c3e2 a6b7 h4h5 b7a6 g5h4 a6d3 e2d4 b6a6 d4f3 a6b5",
    ),
}


def one(source, old, new):
    assert source.count(old) == 1, old
    return source.replace(old, new, 1)


def scan_twice(source):
    """Check repetition at qsearch entry even after negamax has checked that position."""
    source = one(source, '''int16[:, ::1], float64[::1], int32, boolean))
def qsearch''', '''int16[:, ::1], float64[::1], int32))
def qsearch''')
    source = one(source, "mode, tbl_mg, tbl_eg, acc, w1, w2, b2, check_repetition):",
                 "mode, tbl_mg, tbl_eg, acc, w1, w2, b2):")
    source = one(source, "    if check_repetition and ply > 0 and st[ST_HALF] >= 4:",
                 "    if ply > 0 and st[ST_HALF] >= 4:")
    source = one(source, "mode, tbl_mg, tbl_eg, acc, w1, w2, b2, ply >= 0)",
                 "mode, tbl_mg, tbl_eg, acc, w1, w2, b2)")
    source = one(source, "        # The current node was checked above. Only recursive qsearch needs another check.\n", "")
    return one(source, '''        return qsearch(bd, st, undo, hs, mvbuf, scbuf, alpha, beta, sinfo, tinfo, tt, caphist, sbuf, corr,
                       mode, tbl_mg, tbl_eg, acc, w1, w2, b2, no)''', '''        return qsearch(bd, st, undo, hs, mvbuf, scbuf, alpha, beta, sinfo, tinfo, tt, caphist, sbuf, corr,
                       mode, tbl_mg, tbl_eg, acc, w1, w2, b2)''')


def inline_scan(source):
    return one(source, "int64, int64))\ndef is_repetition",
               'int64, int64), inline="always")\ndef is_repetition')


def extract(commit, dest):
    archive = subprocess.check_output(["git", "archive", "--format=zip", commit, "sage_epyc"])
    with ZipFile(BytesIO(archive)) as package:
        for name in package.namelist():
            path = Path(name)
            assert path.parts[0] == "sage_epyc" and ".." not in path.parts and not path.is_absolute()
            if not name.endswith("/"):
                target = dest / path
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(package.read(name))


def make_benchmark(scratch):
    old = subprocess.check_output(["git", "show", HARNESS + ":testing/terminal_scoring.py"]).decode()
    old = one(old, "def benchmark(engine, zs, depth, rounds, expanded, worker):\n    positions = bench_corpus(expanded)",
              "\n".join((f"HISTORIES = {HISTORIES!r}", "", "",
                         "def benchmark(engine, zs, depth, rounds, expanded, worker):",
                         "    positions = bench_corpus(expanded)",
                         "    history_fens = {}",
                         "    for name, (initial, moves) in HISTORIES.items():",
                         "        board = chess.Board(initial)",
                         "        history_fens[name] = []",
                         "        for move in moves.split():",
                         "            history_fens[name].append(board.fen())",
                         "            board.push_uci(move)",
                         "        assert board.legal_moves.count() > 1 and not board.is_repetition(3)",
                         "        positions[name] = board.fen()",
                         "",
                         "    def reset(name):",
                         "        engine.new_game()",
                         "        for previous in history_fens.get(name, ()):",
                         "            engine.set_position(previous)")))
    old = one(old, "    for fen in positions.values():\n        assert chess.Board(fen).is_valid(), fen\n        engine.new_game()",
              "    for name, fen in positions.items():\n        assert chess.Board(fen).is_valid(), fen\n        reset(name)")
    old = one(old, "            engine.new_game()\n            start = time.perf_counter()",
              "            reset(name)\n            start = time.perf_counter()")
    old = one(old, "seconds=elapsed, move=move, score=score,",
              "seconds=elapsed, move=move, score=score, game_plies=len(history_fens.get(name, ())),")
    (scratch / "bench.py").write_text(old, encoding="utf-8", newline="\n")
    controller = subprocess.check_output(["git", "show", HARNESS + ":" + CONTROLLER]).decode()
    controller = one(controller, 'Path(__file__).resolve().parents[5] / "testing" / "terminal_scoring.py"',
                     'Path(__file__).resolve().with_name("bench.py")')
    (scratch / "paired_timing.py").write_text(controller, encoding="utf-8", newline="\n")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("scratch", type=Path)
    args = parser.parse_args()
    args.scratch.mkdir(parents=True)
    extract(BASE, args.scratch / "base")
    for name, transform in (("candidate", lambda source: source),
                            ("scan-twice", scan_twice), ("inline-scan", inline_scan)):
        engine = args.scratch / name / "sage_epyc"
        shutil.copytree(args.scratch / "base" / "sage_epyc", engine)
        shutil.copyfile("sage_epyc/zboard.py", engine / "zboard.py")
        source = Path("sage_epyc/zsearch.py").read_text(encoding="utf-8")
        (engine / "zsearch.py").write_text(transform(source), encoding="utf-8", newline="\n")
    make_benchmark(args.scratch)


if __name__ == "__main__":
    main()

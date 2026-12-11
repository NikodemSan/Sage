"""Prepare the pinned baseline and one comparison variant in scratch."""
import argparse
from io import BytesIO
from pathlib import Path
import runpy
import shutil
import subprocess
from zipfile import ZipFile

BASE = "5df4e2f5bfe9abeb8fe37f190eafb56ff0614f38"
BENCH = "12b143725a8b1acacd49faffd251a9a90bae7a26"
CONTROLLER = "research/experiments/codex/terminal-scoring/optimization/paired_timing.py"


def one(src, old, new):
    assert src.count(old) == 1, old
    return src.replace(old, new, 1)


def stateless(src):
    """Keep the raw target and check legality at every hash site."""
    src = one(src, "st[ST_EP] = ep if ep_is_legal(bd, st, ep, st[ST_SIDE]) else 0",
              "st[ST_EP] = ep")
    needle = "    if ep != 0:\n        h ^= Z_EP[ep]"
    assert src.count(needle) == 3
    src = src.replace(needle, "    if ep != 0 and ep_is_legal(bd, st, ep, st[ST_SIDE]):\n        h ^= Z_EP[ep]")
    return one(src, """        if ep_is_legal(bd, st, ep, side ^ 1):
            st[ST_EP] = ep
            h ^= Z_EP[ep]""", """        st[ST_EP] = ep
        if ep_is_legal(bd, st, ep, side ^ 1):
            h ^= Z_EP[ep]""")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("scratch", type=Path)
    args = parser.parse_args()
    root = args.scratch
    root.mkdir(parents=True)
    archive = subprocess.check_output(["git", "archive", "--format=zip", BASE, "sage_epyc"])
    base = root / "base"
    with ZipFile(BytesIO(archive)) as z:
        for name in z.namelist():
            rel = Path(name)
            assert rel.parts[0] == "sage_epyc" and not rel.is_absolute() and ".." not in rel.parts
            if not name.endswith("/"):
                dest = base / rel
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_bytes(z.read(name))
    source = Path("sage_epyc/zboard.py").read_text(encoding="utf-8")
    for name, board_code in (("canonical", source), ("stateless", stateless(source))):
        dest = root / name / "sage_epyc"
        shutil.copytree(base / "sage_epyc", dest)
        (dest / "zboard.py").write_text(board_code, encoding="utf-8", newline="\n")
    benchmark = subprocess.check_output(["git", "show", BENCH + ":testing/terminal_scoring.py"]).decode()
    test = runpy.run_path("testing/ep_hash.py")
    chess = test["chess"]
    targets = {}
    for case, (fen, push, _, _) in test["CASES"].items():
        if case == "no_capturer":
            continue
        board = chess.Board(fen)
        board.push_uci(push)
        targets["ep-" + case] = board.fen(en_passant="fen")
    benchmark = one(benchmark, "        positions.update(ENDING_POSITIONS)",
                    f"        positions.update(ENDING_POSITIONS)\n        positions.update({targets!r})")
    benchmark = one(benchmark, '    emit(mode=args.mode, baseline=BASELINE, weights_sha256=digest,',
                    '''    emit(mode=args.mode, baseline=BASELINE, weights_sha256=digest,
         board_sha256=hashlib.sha256((directory / "zboard.py").read_bytes().replace(b"\\r\\n", b"\\n")).hexdigest(),''')
    (root / "bench.py").write_text(benchmark, encoding="utf-8", newline="\n")
    paired = subprocess.check_output(["git", "show", BENCH + ":" + CONTROLLER]).decode()
    paired = one(paired, 'Path(__file__).resolve().parents[5] / "testing" / "terminal_scoring.py"',
                 'Path(__file__).resolve().with_name("bench.py")')
    (root / "paired_timing.py").write_text(paired, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()

"""Build detached copies for a search-identical pawn correction key comparison."""

import argparse
import difflib
import io
from pathlib import Path
import shutil
import subprocess
from zipfile import ZipFile

from bench import CPUS, DEPTH, HARD_MS, ROOT, sha, write


PIN = "5df4e2f5bfe9abeb8fe37f190eafb56ff0614f38"
NET = "e828d392dd77208ca1d5da81e8dfead9183acd71e94d1537035eb12f53f865e6"


def replace(source, before, after):
    assert source.count(before) == 1, before
    return source.replace(before, after)


def board_source(source):
    source = replace(source, "MAX_PLY = 128\n", """ST_PAWN_KEY = 8
PAWN_KEY_MASK = (1 << 31) - 1
MAX_PLY = 128
""")
    source = replace(source, "    undo = np.zeros((MAX_PLY + 2, 4), dtype=np.int32)\n",
                     "    undo = np.zeros((MAX_PLY + 2, 5), dtype=np.int32)\n")
    source = replace(source, "    rows = parts[0].split(\"/\")\n",
                     "    rows = parts[0].split(\"/\")\n    pawn_key = 0\n")
    source = replace(source, "                bd[SQ120[rank * 8 + f]] = p\n", """                square = SQ120[rank * 8 + f]
                bd[square] = p
                if p == WP or p == BP:
                    pawn_key ^= int(Z_PIECE[p, square]) & PAWN_KEY_MASK
""")
    source = replace(source, "    st[ST_SIDE] = WHITE if parts[1] == \"w\" else BLACK\n", """    st[ST_PAWN_KEY] = pawn_key
    st[ST_SIDE] = WHITE if parts[1] == "w" else BLACK
""")
    source = replace(source, "    st[ST_HALF] = undo[ply, 3]\n\n    p = bd[to]\n", """    st[ST_HALF] = undo[ply, 3]
    st[ST_PAWN_KEY] = undo[ply, 4]

    p = bd[to]
""")
    source = replace(source, "    undo[ply, 3] = st[ST_HALF]\n\n    h ^= Z_CASTLE[st[ST_CASTLE]]\n", """    undo[ply, 3] = st[ST_HALF]
    pawn_key = st[ST_PAWN_KEY]
    undo[ply, 4] = pawn_key

    h ^= Z_CASTLE[st[ST_CASTLE]]
""")
    source = replace(source, """        h ^= Z_PIECE[bd[csq], csq]
        bd[csq] = EMPTY
        undo[ply, 0] = BP if side == WHITE else WP
    elif cap != EMPTY:
        h ^= Z_PIECE[cap, to]
        st[ST_HALF] = 0
    if p == WP or p == BP:
        st[ST_HALF] = 0

    bd[fr] = EMPTY
    h ^= Z_PIECE[p, fr]
""", """        captured_key = Z_PIECE[bd[csq], csq]
        h ^= captured_key
        pawn_key ^= captured_key & PAWN_KEY_MASK
        bd[csq] = EMPTY
        undo[ply, 0] = BP if side == WHITE else WP
    elif cap != EMPTY:
        captured_key = Z_PIECE[cap, to]
        h ^= captured_key
        if cap == WP or cap == BP:
            pawn_key ^= captured_key & PAWN_KEY_MASK
        st[ST_HALF] = 0

    bd[fr] = EMPTY
    from_key = Z_PIECE[p, fr]
    h ^= from_key
    if p == WP or p == BP:
        st[ST_HALF] = 0
        pawn_key ^= from_key & PAWN_KEY_MASK
        if not promo:
            pawn_key ^= Z_PIECE[p, to] & PAWN_KEY_MASK
    st[ST_PAWN_KEY] = pawn_key
""")
    return source


def search_source(source):
    source = replace(source, "    make_move, make_null,", "    PAWN_KEY_MASK, ST_PAWN_KEY, make_move, make_null,")
    source = replace(source, "CORR_MAX = 64 * CORR_GRAIN\n", "CORR_MAX = 64 * CORR_GRAIN\nassert (CORR_SIZE - 1) <= PAWN_KEY_MASK\n")
    source = replace(source, "corrected(corr, side, pawn_key(bd), raw)", "corrected(corr, side, st[ST_PAWN_KEY], raw)")
    return replace(source, "pkey = pawn_key(bd)", "pkey = st[ST_PAWN_KEY]")


def prepare(repo, cases, timed_cases):
    pin = ROOT / "engines/pin"
    pin.mkdir(parents=True)
    blob = subprocess.check_output(["git", "-C", str(repo), "archive", "--format=zip", PIN, "sage_epyc"])
    with ZipFile(io.BytesIO(blob)) as archive:
        for name in archive.namelist():
            path = Path(name)
            if len(path.parts) == 2 and path.suffix in (".py", ".npz"):
                (pin / path.name).write_bytes(archive.read(name))
    assert sha(pin / "weights.npz") == NET
    candidate = ROOT / "engines/candidate"
    shutil.copytree(pin, candidate)
    changes = []
    for name, update in (("zboard.py", board_source), ("zsearch.py", search_source)):
        original = (pin / name).read_text(encoding="utf-8")
        revised = update(original)
        (candidate / name).write_text(revised, encoding="utf-8", newline="\n")
        changes.extend(difflib.unified_diff(original.splitlines(keepends=True), revised.splitlines(keepends=True),
                                            fromfile="a/sage_epyc/" + name, tofile="b/sage_epyc/" + name))
    (ROOT / "candidate.patch").write_text("".join(changes), encoding="utf-8", newline="\n")
    (ROOT / "raw").mkdir()
    shutil.copyfile(cases, ROOT / "fixed-cases.json")
    shutil.copyfile(timed_cases, ROOT / "timed-cases.json")
    write("plan.json", dict(
        source=PIN, weights_sha256=NET, threads_per_engine=1, cpus=CPUS, tt_mib=128,
        history_prime_depth=8, history_prime_last_own_turns=3, fixed_depth=DEPTH, equal_time_ms=HARD_MS,
        modes={"fixed": "ABBA / BAAB, paired on lane, repeat twice",
               "timed": "AB / BA, paired on lane, once, run only if separately justified"},
        fixed_cases_sha256=sha(ROOT / "fixed-cases.json"), timed_cases_sha256=sha(ROOT / "timed-cases.json"),
        gate="Require all recorded iterations to match on nodes, score and move. Advance on a median "
             "speed gain of at least 2% overall with a speed gain in both repeats and in the ordinary set. "
             "Retain a gain below this threshold as preliminary throughput evidence. Fixed depth gives no Elo estimate.",
        engines={arm: {path.name: sha(path) for path in (ROOT / "engines" / arm).iterdir()}
                 for arm in ("pin", "candidate")},
    ))


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    for name in ("repo", "cases", "timed_cases"):
        cli.add_argument(name, type=Path)
    args = cli.parse_args()
    prepare(args.repo, args.cases, args.timed_cases)

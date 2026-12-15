"""Create detached Sage EPYC copies for the cached-move-first prototype."""

import argparse
import difflib
import io
import shutil
import subprocess
from pathlib import Path
from zipfile import ZipFile

from bench import ROOT, ARMS, sha, write


PIN = "5df4e2f5bfe9abeb8fe37f190eafb56ff0614f38"
NET = "e828d392dd77208ca1d5da81e8dfead9183acd71e94d1537035eb12f53f865e6"

VALIDATOR = '''@fixed((int8[::1], int32[::1], int32))
def stageable_move(bd, st, move):
    """Check ordinary cached moves before make_move checks king safety."""
    if move <= 0 or move >> 21 or move & (M_PROMO | F_EP | F_CASTLE):
        return False
    fr = move & M_FROM
    to = (move & M_TO) >> 7
    if fr >= 120 or to >= 120:
        return False
    piece = bd[fr]
    target = bd[to]
    side = st[ST_SIDE]
    if piece <= EMPTY or PIECE_COLOR[piece] != side or target == OFF:
        return False
    capture = move & F_CAPTURE != 0
    if capture:
        if target == EMPTY or PIECE_COLOR[target] == side or PIECE_TYPE[target] == 6:
            return False
    elif target != EMPTY:
        return False

    kind = PIECE_TYPE[piece]
    double = move & F_DOUBLE != 0
    if kind == 1:
        if to < 31 or to > 88:
            return False
        step = 10 if side == WHITE else -10
        distance = to - fr
        if double:
            home = 3 if side == WHITE else 8
            return not capture and fr // 10 == home and distance == 2 * step and bd[fr + step] == EMPTY
        if capture:
            return abs(distance - step) == 1
        return distance == step
    if double:
        return False

    files = to % 10 - fr % 10
    ranks = to // 10 - fr // 10
    if kind == 2:
        return abs(files) * abs(ranks) == 2
    if kind == 6:
        return abs(files) <= 1 and abs(ranks) <= 1

    if files == 0 and kind != 3:
        step = 10 if ranks > 0 else -10
    elif ranks == 0 and kind != 3:
        step = 1 if files > 0 else -1
    elif abs(files) == abs(ranks) and kind != 4:
        step = (10 if ranks > 0 else -10) + (1 if files > 0 else -1)
    else:
        return False
    sq = fr + step
    while sq != to:
        if bd[sq] != EMPTY:
            return False
        sq += step
    return True


'''

EAGER_ENTRY = '''    mv = mvbuf[ply]
    sc = scbuf[ply]
    n = gen_moves(bd, st, mv, False)
    score_moves(bd, mv, sc, n, tt_move, killers, history, cont, caphist, ply, prev_pt, prev2_pt, counter_move)
'''

STAGED_ENTRY = '''    mv = mvbuf[ply]
    sc = scbuf[ply]
    staged = (STAGED_TT and depth == 1 and tt_move != 0 and not is_root and beta - alpha == 1
              and not incheck and excluded == 0 and stageable_move(bd, st, tt_move))
    n = -1
'''

EAGER_STEP = '''    for i in range(n):
        m = pick_next(bd, mv, sc, n, i, sbuf)
        move_score = sc[i]
        sc[i] = SC_SKIPPED
'''

STAGED_STEP = '''    i = -1
    while True:
        i += 1
        if staged and i == 0:
            m = tt_move
            move_score = SC_TT
        else:
            if n < 0:
                n = gen_moves(bd, st, mv, False)
                score_moves(bd, mv, sc, n, tt_move, killers, history, cont, caphist, ply,
                            prev_pt, prev2_pt, counter_move)
                if staged:
                    # Put the cached move into the same slot as the eager picker.
                    # Preserve its tried status for history penalties after a later cutoff.
                    pick_next(bd, mv, sc, n, 0, sbuf)
                    sc[0] = SC_TRIED if legal else SC_SKIPPED
            if i >= n:
                break
            m = pick_next(bd, mv, sc, n, i, sbuf)
            move_score = sc[i]
        sc[i] = SC_SKIPPED
'''


def replace_once(source, old, new):
    assert source.count(old) == 1, old
    return source.replace(old, new)


def stage_sources(pin):
    board = (pin / "zboard.py").read_text(encoding="utf-8")
    site = "# --- make / unmake"
    board = replace_once(board, site, VALIDATOR + site)
    search = (pin / "zsearch.py").read_text(encoding="utf-8")
    search = replace_once(search, "STAGED_TT = False", "STAGED_TT = True")
    search = replace_once(search, "    make_move, make_null,", "    make_move, stageable_move, make_null,")
    search = replace_once(search, EAGER_ENTRY, STAGED_ENTRY)
    # The quiescence loop uses the same picker entry. Change only main search.
    index = search.index("def negamax(")
    search = search[:index] + replace_once(search[index:], EAGER_STEP, STAGED_STEP)
    check_site = "        gives_check = attacked(bd, nksq, side)\n"
    search = replace_once(search, check_site, check_site + """        if staged and i == 0 and gives_check:
            # A checking move enters main search even at depth one. Score the
            # remaining moves now, before the child can update move history.
            unmake_move(bd, st, undo, m)
            n = gen_moves(bd, st, mv, False)
            score_moves(bd, mv, sc, n, tt_move, killers, history, cont, caphist, ply,
                        prev_pt, prev2_pt, counter_move)
            pick_next(bd, mv, sc, n, 0, sbuf)
            sc[0] = SC_TRIED
            make_move(bd, st, undo, hs, m)
""")
    return {"zboard.py": board, "zsearch.py": search}


def prepare(repo, fixed_cases, equal_time_cases):
    blob = subprocess.check_output(["git", "-C", str(repo), "archive", "--format=zip", PIN, "sage_epyc"])
    pin = ROOT / "engines/pin"
    pin.mkdir(parents=True)
    with ZipFile(io.BytesIO(blob)) as archive:
        for name in archive.namelist():
            path = Path(name)
            if len(path.parts) == 2 and path.suffix in (".py", ".npz"):
                (pin / path.name).write_bytes(archive.read(name))
    assert sha(pin / "weights.npz") == NET
    candidate = ROOT / "engines/candidate"
    shutil.copytree(pin, candidate)
    changes = []
    for name, new in stage_sources(pin).items():
        old = (pin / name).read_text(encoding="utf-8")
        (candidate / name).write_text(new, encoding="utf-8", newline="\n")
        changes.extend(difflib.unified_diff(old.splitlines(keepends=True), new.splitlines(keepends=True),
                                            fromfile="a/sage_epyc/" + name, tofile="b/sage_epyc/" + name))
    (ROOT / "candidate.patch").write_text("".join(changes), encoding="utf-8", newline="\n")
    (ROOT / "raw").mkdir()
    shutil.copyfile(fixed_cases, ROOT / "fixed-cases.json")
    shutil.copyfile(equal_time_cases, ROOT / "timed-cases.json")

    from bench import CPUS, DEPTH, HARD_MS, ORACLE_HASH
    write("plan.json", dict(
        source=PIN, variant="depth one with pre-scored fallback on checks", weights_sha256=NET, threads_per_engine=1, cpus=CPUS, tt_mib=128,
        history_prime_depth=8, history_prime_last_own_turns=3, fixed_depth=DEPTH, equal_time_ms=HARD_MS,
        modes={"fixed": "ABBA / BAAB, paired on lane, repeat twice",
               "timed": "AB / BA, paired on lane, once, run only after the fixed-depth decision"},
        oracle_sha256=ORACLE_HASH, oracle_depths=[20, 22], oracle_hash_mib=64,
        fixed_cases_sha256=sha(ROOT / "fixed-cases.json"),
        timed_cases_sha256=sha(ROOT / "timed-cases.json"),
        evaluation="Use paired warm elapsed time and node counts at fixed depth. A repeatable speed "
                   "gain of at least 2% with valid roots merits equal-time screening. Include "
                   "unchanged positions in the move-quality comparison.",
        engines={label: {path.name: sha(path) for path in (ROOT / "engines" / label).iterdir()}
                 for label in ARMS},
    ))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("repo", type=Path)
    parser.add_argument("fixed_cases", type=Path)
    parser.add_argument("equal_time_cases", type=Path)
    args = parser.parse_args()
    prepare(args.repo, args.fixed_cases, args.equal_time_cases)


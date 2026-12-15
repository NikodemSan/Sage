"""Measure the share of Sage main searches that a cached first move already ends."""

import argparse
import ctypes
import difflib
import hashlib
import io
import json
import os
from pathlib import Path
import random
import subprocess
import sys
from zipfile import ZipFile


ROOT = Path(__file__).resolve().parent
PIN = "5df4e2f5bfe9abeb8fe37f190eafb56ff0614f38"
NET = "e828d392dd77208ca1d5da81e8dfead9183acd71e94d1537035eb12f53f865e6"
CPUS = [0, 2, 4, 6, 8, 10]
DEPTH = 16
SEED = 121116
COUNTERS = (
    "qnodes", "tt_bound_cuts", "move_lists", "generated",
    "loop_cuts", "tt_first_cuts", "tt_first_other_moves",
    "eligible_tt_hints", "eligible_tt_legal", "eligible_tt_cuts",
    "eligible_other_moves",
)
SITES = (
    ("                return tt_score\n\n    # static evaluation", 
     "                sinfo[SI_PROBE_TT_BOUND_CUTS] += 1\n                return tt_score\n\n    # static evaluation"),
    ("    score_moves(bd, mv, sc, n, tt_move, killers, history, cont, caphist, ply, prev_pt, prev2_pt, counter_move)\n\n",
     "    score_moves(bd, mv, sc, n, tt_move, killers, history, cont, caphist, ply, prev_pt, prev2_pt, counter_move)\n"
     "    sinfo[SI_PROBE_MOVE_LISTS] += 1\n"
     "    sinfo[SI_PROBE_GENERATED] += n\n"
     "    eligible_hint = tt_move != 0 and not is_root and not pv_node and not incheck and excluded == 0\n"
     "    if eligible_hint:\n"
     "        sinfo[SI_PROBE_ELIGIBLE_TT_HINTS] += 1\n\n"),
    ("        if is_root:\n            if sinfo[SI_AVOID_REVISIT]", 
     "        if eligible_hint and i == 0 and m == tt_move:\n"
     "            sinfo[SI_PROBE_ELIGIBLE_TT_LEGAL] += 1\n"
     "        if is_root:\n            if sinfo[SI_AVOID_REVISIT]"),
    ("                if alpha >= beta:\n                    bonus = min(HIST_BONUS_MULT",
     "                if alpha >= beta:\n"
     "                    sinfo[SI_PROBE_LOOP_CUTS] += 1\n"
     "                    if i == 0 and m == tt_move:\n"
     "                        sinfo[SI_PROBE_TT_FIRST_CUTS] += 1\n"
     "                        sinfo[SI_PROBE_TT_FIRST_OTHER_MOVES] += n - 1\n"
     "                        if eligible_hint:\n"
     "                            sinfo[SI_PROBE_ELIGIBLE_TT_CUTS] += 1\n"
     "                            sinfo[SI_PROBE_ELIGIBLE_OTHER_MOVES] += n - 1\n"
     "                    bonus = min(HIST_BONUS_MULT"),
)


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def read(name):
    return json.loads((ROOT / name).read_bytes())


def write(name, value):
    path = ROOT / name
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(value, indent=2) + "\n", encoding="utf-8")
    temporary.replace(path)


def replace_one(text, old, new):
    assert text.count(old) == 1, old
    return text.replace(old, new)


def instrument(source):
    names = ", ".join(f"SI_PROBE_{counter.upper()}" for counter in COUNTERS)
    size = 12 + len(COUNTERS)
    source = replace_one(source, "SI_SIZE = 12\n", f"{names} = range(12, {size})\nSI_SIZE = {size}\n")
    q_start = source.index("def qsearch(")
    q_end = source.index("def negamax(")
    q = source[q_start:q_end]
    q = replace_one(q, "    sinfo[SI_NODES] += 1\n",
                    "    sinfo[SI_NODES] += 1\n    sinfo[SI_PROBE_QNODES] += 1\n")
    main = source[q_end:]
    for old, new in SITES:
        main = replace_one(main, old, new)
    return source[:q_start] + q + main


def select_cases(pgns, saved):
    import chess
    import chess.pgn

    rng = random.Random(SEED)
    options = {phase: {} for phase in ("late", "middle", "early")}
    for pgn in pgns:
        with pgn.open(encoding="utf-8-sig") as stream:
            number = 0
            while game := chess.pgn.read_game(stream):
                number += 1
                assert not game.errors
                board = game.board()
                opening = board.fen()
                baseline_white = game.headers["White"] == "baseline"
                assert game.headers["White" if baseline_white else "Black"] == "baseline"
                result = game.headers["Result"]
                outcome = "draw" if result == "1/2-1/2" else (
                    "win" if result == ("1-0" if baseline_white else "0-1") else "loss")
                prefix = []
                for move in game.mainline_moves():
                    turn = board.fullmove_number
                    phase = "early" if 10 <= turn <= 18 else "middle" if 22 <= turn <= 36 else (
                        "late" if turn >= 42 else None)
                    if (phase is not None and board.turn == baseline_white and len(prefix) >= 4
                            and board.legal_moves.count() >= 2 and not board.is_game_over()
                            and board.occupied.bit_count() >= 5):
                        row = dict(group="ordinary", phase=phase, outcome=outcome,
                                   game=f"{pgn.parent.name}-{number}", fen=board.fen(),
                                   prefix=prefix.copy(), opening=opening, played=move.uci())
                        options[phase].setdefault(opening, []).append(row)
                    prefix.append(board.fen())
                    board.push(move)

    ordinary = []
    used = set()
    for phase, openings in options.items():
        pool = sorted(set(openings) - used)
        rng.shuffle(pool)
        assert len(pool) >= 6, (phase, len(pool))
        for opening in pool[:6]:
            ordinary.append(rng.choice(openings[opening]))
            used.add(opening)
    rng.shuffle(ordinary)

    challenge = [dict(group="saved_loss", game=case["game"], fen=case["fen"],
                      prefix=[], played=case["played"])
                 for case in json.loads(saved.read_bytes()) if case["game"] in (86, 283, 291)]
    assert len(challenge) == 3
    assert len({row["fen"] for row in ordinary + challenge}) == 21
    return ordinary + challenge


def prepare(repo, replication, saved):
    pgns = sorted(replication.glob("cpu*/match.pgn"))
    assert len(pgns) == 4
    cases = select_cases(pgns, saved)
    blob = subprocess.check_output(["git", "-C", str(repo), "archive", "--format=zip", PIN, "sage_epyc"])
    with ZipFile(io.BytesIO(blob)) as archive:
        for label in ("pin", "probe"):
            target = ROOT / "engines" / label
            target.mkdir(parents=True)
            for name in archive.namelist():
                path = Path(name)
                if len(path.parts) == 2 and path.suffix in (".py", ".npz"):
                    (target / path.name).write_bytes(archive.read(name))
            assert sha(target / "weights.npz") == NET
    original = (ROOT / "engines/pin/zsearch.py").read_text(encoding="utf-8")
    modified = instrument(original)
    (ROOT / "engines/probe/zsearch.py").write_text(modified, encoding="utf-8", newline="\n")
    diff = difflib.unified_diff(original.splitlines(keepends=True), modified.splitlines(keepends=True),
                                fromfile="a/sage_epyc/zsearch.py", tofile="b/sage_epyc/zsearch.py")
    (ROOT / "probe.patch").write_text("".join(diff), encoding="utf-8", newline="\n")
    (ROOT / "raw").mkdir()
    write("cases.json", cases)
    write("plan.json", dict(source=PIN, weights_sha256=NET, depth=DEPTH, tt_mib=128,
                            cpus=CPUS, engine_threads=1, seed=SEED, cases_sha256=sha(ROOT / "cases.json"),
                            ordinary_games="18 independent openings, six per move-number band",
                            saved_losses=[86, 283, 291],
                            past_turns_primed=3, prime_depth=8, hard_ms=60000, allow_rescue=False,
                            prototype_signal="An ordinary-case median of at least 10% of move lists on the "
                                             "conservative staged path, with the opportunities spread over games.",
                            inputs={**{p.parent.name: sha(p) for p in pgns}, "saved_cases": sha(saved)},
                            engines={label: {p.name: sha(p) for p in (ROOT / "engines" / label).iterdir()}
                                     for label in ("pin", "probe")}))
    print("Prepared 21 positions.", flush=True)


def worker(label, lane, warm):
    if not ctypes.windll.kernel32.SetProcessAffinityMask(ctypes.c_void_p(-1), ctypes.c_size_t(1 << CPUS[lane])):
        raise ctypes.WinError()
    for key in tuple(os.environ):
        if key.upper().startswith("SAGE_"):
            del os.environ[key]
    directory = ROOT / "engines" / label
    os.environ["SAGE_NUMBA_CACHE"] = "1"
    os.environ["NUMBA_CACHE_DIR"] = str(directory / "__numba_cache__")
    expected = read("plan.json")["engines"][label]
    assert all(sha(directory / key) == value for key, value in expected.items())
    sys.path.insert(0, str(directory))
    from agent import ENGINE
    if warm:
        return
    import chess
    import numba
    import numpy

    records = []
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
        assert not info["stats"]["stop"] and depth == DEPTH, (index, depth, info)
        assert chess.Move.from_uci(move) in chess.Board(case["fen"]).legal_moves
        iterations = [{k: row[k] for k in ("depth", "move", "score_cp", "nodes")} for row in info["iterations"]]
        records.append(dict(index=index, move=move, score=score, depth=depth, nodes=info["stats"]["nodes"],
                            iterations=iterations,
                            counters=dict(zip(COUNTERS, map(int, ENGINE.sinfo[12:]))) if label == "probe" else {}))
    write(f"raw/{label}-{lane}.json", dict(plan_sha256=sha(ROOT / "plan.json"), cpu=CPUS[lane],
                                           python=sys.version, numba=numba.__version__,
                                           numpy=numpy.__version__, chess=chess.__version__, records=records))
    print(f"{label} lane {lane} verified depth for {len(records)} positions", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    subs = parser.add_subparsers(dest="command", required=True)
    prepare_args = subs.add_parser("prepare")
    for name in ("repo", "replication", "saved"):
        prepare_args.add_argument(name, type=Path)
    worker_args = subs.add_parser("worker")
    worker_args.add_argument("label", choices=("pin", "probe"))
    worker_args.add_argument("lane", type=int, choices=range(len(CPUS)))
    worker_args.add_argument("--warm", action="store_true")
    args = parser.parse_args()
    if args.command == "prepare":
        prepare(args.repo, args.replication, args.saved)
    else:
        worker(args.label, args.lane, args.warm)


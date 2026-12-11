"""Replay selected loss positions at fixed depth and ablate TT clock policies."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import sys

STUDY = Path(__file__).resolve().parent.parent
PAIRED = STUDY / "clock-tag-paired"
ARMS = {
    "untagged": None,
    "published_tag": None,
    "packed_control": (False, False, False),
    "replace_only": (False, False, True),
    "reject_only": (True, True, False),
    "exact_tag": (True, True, True),
    "reject_scores_only": (True, False, True),
    "reject_raw_only": (False, True, True),
    "guard_cutoffs_only": (False, False, True),
}
COUNTERS = (
    "mismatch_main", "mismatch_q", "mismatch_raw_available",
    "mismatch_cutoff_eligible_main", "mismatch_cutoff_eligible_q",
    "cutoff_main", "cutoff_q", "raw_evaluations",
    "deep_replace_opportunity", "deep_replaced", "singular_eligible",
)


def emit(row):
    print(json.dumps(row, sort_keys=True), flush=True)


def replace(source, old, new, count=1):
    assert source.count(old) == count, old
    return source.replace(old, new)


def instrument(source, policy, *, guard_cutoffs_only=False):
    guard_score, guard_raw, replace_deep = policy
    declaration = "\n".join(f"SI_{name} = {i}" for i, name in enumerate(COUNTERS, 12))
    source = replace(source, "SI_SIZE = 12", f"{declaration}\nSI_SIZE = {12 + len(COUNTERS)}")
    source = replace(
        source,
        "int64, int64))\ndef tt_store(tt, key, move, score, depth, flag, ply, gen, raw_eval, half):",
        "int64, int64, int64[::1]))\n"
        "def tt_store(tt, key, move, score, depth, flag, ply, gen, raw_eval, half, sinfo):",
    )
    source = replace(source, "sinfo[SI_GEN], raw, half)", "sinfo[SI_GEN], raw, half, sinfo)", 3)
    source = replace(
        source,
        "        if old_half == half and old_gen == gen and old_depth > depth + 2 and flag != TT_EXACT:\n"
        "            return\n",
        "        if old_gen == gen and old_depth > depth + 2 and flag != TT_EXACT:\n"
        "            if old_half != half:\n"
        "                sinfo[SI_deep_replace_opportunity] += 1\n"
        f"            if old_half == half or not {replace_deep}:\n"
        "                return\n"
        "            sinfo[SI_deep_replaced] += 1\n",
    )
    start = "        tt_hit = ((data >> TT_HALF_SHIFT) & TT_HALF_MASK) == half\n"
    for phase, left, right in (
        ("q", "def qsearch(", "def negamax("), ("main", "def negamax(", "def find_pv("),
    ):
        begin, end = source.index(left), source.index(right)
        chunk = source[begin:end]
        depth_check = " and int((data >> 37) & 0xFF) >= depth" if phase == "main" else ""
        chunk = replace(
            chunk, start,
            "        same_clock = ((data >> TT_HALF_SHIFT) & TT_HALF_MASK) == half\n"
            f"        tt_hit = same_clock or not {guard_score}\n"
            f"        if same_clock or not {guard_raw}:\n"
            "            raw = int(tt_raw(tt, idx))\n"
            "        if not same_clock:\n"
            f"            sinfo[SI_mismatch_{phase}] += 1\n"
            "            sinfo[SI_mismatch_raw_available] += tt_raw(tt, idx) != EVAL_NONE\n"
            f"            if not pv_node{depth_check}:\n"
            "                cross_score = int((data >> 21) & 0xFFFF) - 32768\n"
            "                if cross_score > MATE_BOUND:\n"
            "                    cross_score -= ply\n"
            "                elif cross_score < -MATE_BOUND:\n"
            "                    cross_score += ply\n"
            "                cross_flag = int((data >> 45) & 0x3)\n"
            "                if (cross_flag == TT_EXACT or (cross_flag == TT_LOWER and cross_score >= beta)\n"
            "                        or (cross_flag == TT_UPPER and cross_score <= alpha)):\n"
            f"                    sinfo[SI_mismatch_cutoff_eligible_{phase}] += 1\n",
        )
        chunk = replace(chunk, "        raw = int(tt_raw(tt, idx))\n        if tt_score", "        if tt_score")
        if guard_cutoffs_only:
            cutoff_condition = "        if not pv_node" + (" and tt_depth >= depth" if phase == "main" else "")
            next_line = ":\n            if tt_flag"
            chunk = replace(chunk, cutoff_condition + next_line,
                            cutoff_condition + " and same_clock" + next_line)
        chunk = replace(chunk, "                return tt_score\n",
                        f"                sinfo[SI_cutoff_{phase}] += 1\n                return tt_score\n")
        chunk = replace(chunk, "        if raw == EVAL_NONE:\n",
                        "        if raw == EVAL_NONE:\n            sinfo[SI_raw_evaluations] += 1\n")
        if phase == "main":
            chunk = replace(chunk, "    aux = 1 if do_null", "    sinfo[SI_singular_eligible] += se_ok\n    aux = 1 if do_null")
        source = source[:begin] + chunk + source[end:]
    return source


def select():
    """One early score drop and one opening control for each tagged loss."""
    import chess

    cases = []
    for cpu in (0, 2, 4, 6):
        rows = iter(map(json.loads, (PAIRED / f"cpu{cpu}/match.jsonl").read_bytes().splitlines()))
        setup = next(rows)
        moves = []
        for row in rows:
            if row["event"] == "move":
                moves.append(row)
            if row["event"] != "game":
                continue
            if row["candidate_score"] == 0:
                label, fen = setup["openings"][row["pair"] - 1]
                board = chess.Board(fen)
                for move in moves:
                    assert board.fen() == move["request"]["fen"]
                    board.push_uci(move["response"]["move"])
                assert board.is_checkmate()
                own = [i for i, move in enumerate(moves) if move["engine"] == "combination-clock"]
                scored = [i for i in own if moves[i]["response"]["score_cp"] is not None
                          and moves[i]["response"]["depth"] >= 4]
                drops = [
                    (moves[a]["response"]["score_cp"] - moves[b]["response"]["score_cp"], b)
                    for a, b in zip(scored, scored[1:])
                    if moves[a]["response"]["score_cp"] >= -180
                    and moves[b]["response"]["score_cp"] >= -350
                ]
                assert drops, label
                drop, target = next((item for item in drops if item[0] >= 60), max(drops))
                for role, index in (("opening", scored[0]), ("drop", target)):
                    history = [move["request"]["fen"] for move in moves[own[0]:index + 1]]
                    cases.append(dict(
                        cpu=cpu, opening=label, role=role,
                        ply=moves[index]["ply"], history=history,
                        warm_indices=[i - own[0] for i in own if i < index][-2:],
                        response=moves[index]["response"],
                        drop_cp=drop if role == "drop" else None,
                    ))
            moves = []
    assert len(cases) == 20
    return cases


def prepare(scratch, out):
    import subprocess
    import runpy

    scratch.mkdir()
    out.mkdir()
    original = scratch / "published"
    subprocess.run([sys.executable, "-B", str(STUDY / "screen.py"), "prepare", str(original)],
                   check=True)
    manifest = json.loads((original / "sources.json").read_bytes())
    expected = json.loads((PAIRED / "plan.json").read_bytes())["sources"]
    for variant, hashes in expected.items():
        assert manifest[variant] == hashes
    legacy = runpy.run_path(str(original / "qsearch_api_pilot.py"))
    sources = {}
    for arm, policy in ARMS.items():
        variant = "combination" if arm == "untagged" else "combination-clock"
        target = scratch / arm
        shutil.copytree(original / variant / "sage_epyc", target)
        assert legacy["digest"](target / "weights.npz") == legacy["NET"]
        source = target / "zsearch.py"
        if policy is not None:
            source.write_text(instrument(source.read_text(encoding="utf-8"), policy,
                                         guard_cutoffs_only=arm == "guard_cutoffs_only"),
                              encoding="utf-8", newline="\n")
        sources[arm] = hashlib.sha256(source.read_bytes()).hexdigest()
    (out / "cases.json").write_text(json.dumps(select(), indent=2) + "\n", encoding="utf-8")
    (out / "source-hashes.json").write_text(json.dumps(sources, indent=2) + "\n", encoding="utf-8")


def worker(directory, out, arm, depth, warm_drops):
    import chess

    sys.path.insert(0, str(directory))
    from agent import ENGINE, WEIGHTS
    import zboard

    def hash_fen(fen):
        zboard.set_fen(ENGINE.bd, ENGINE.st, fen)
        return int(zboard.compute_hash(ENGINE.bd, ENGINE.st))

    def search(fens, hashes, index, depth):
        ENGINE.game_hashes = hashes[:index]
        move, score, reached = ENGINE.search(fens[index], 60000, 60000, max_depth=depth,
                                            allow_rescue=False)
        assert ENGINE.game_hashes == hashes[:index + 1]
        assert chess.Move.from_uci(move) in chess.Board(fens[index]).legal_moves
        assert not ENGINE.last_info["stats"]["stop"]
        return dict(move=move, score_cp=score, depth=reached,
                    nodes=ENGINE.last_info["stats"]["nodes"],
                    iterations=[{k: v for k, v in it.items() if k != "ms"}
                                for it in ENGINE.last_info["iterations"]],
                    counts={key: int(ENGINE.sinfo[12 + i]) for i, key in enumerate(COUNTERS)}
                    if ARMS[arm] is not None else {})

    expected = json.loads((out / "source-hashes.json").read_bytes())[arm]
    assert hashlib.sha256((directory / "zsearch.py").read_bytes()).hexdigest() == expected
    emit(dict(arm=arm, weights=WEIGHTS, source_sha256=expected,
              depth=depth, warm_drops=warm_drops))
    for case in json.loads((out / "cases.json").read_bytes()):
        if warm_drops and case["role"] != "drop":
            continue
        fens = case["history"]
        hashes = [hash_fen(fen) for fen in fens]
        for mode in (("warm",) if warm_drops else ("cold", "warm")):
            if mode == "warm" and not case["warm_indices"]:
                continue
            ENGINE.new_game()
            ENGINE.sinfo[:] = 0
            ENGINE.last_move = 0
            warm = []
            if mode == "warm":
                warm = [search(fens, hashes, i, 8) for i in case["warm_indices"]]
            result = search(fens, hashes, len(fens) - 1, depth)
            emit(dict(opening=case["opening"], role=case["role"], ply=case["ply"],
                      regime=mode, warm=warm, target=result))


def verify_clock(directory, arm):
    import subprocess

    sys.path.insert(0, str(directory))
    import agent
    import zboard
    import zeval
    import zsearch

    pin = json.loads((PAIRED / "plan.json").read_bytes())["clock_tag_source"]
    original = subprocess.check_output(["git", "show", f"{pin}:testing/tt_draw_context.py"]).decode()
    if ARMS[arm] is not None:
        original = replace(original, ", raw, *args)", ", raw, *args, self.e.sinfo)")
    if arm == "reject_only":
        # This arm intentionally retains the deep entry; all lookup checks still apply.
        original = replace(original, 'assert replaced["half_tag"] == 32',
                           'assert replaced["half_tag"] == 1')
    fixture = {"__name__": "tt_draw_context"}
    exec(compile(original, "testing/tt_draw_context.py", "exec"), fixture)
    probe = fixture["Probe"](agent.ENGINE, zboard, zeval, zsearch)
    required = arm in ("exact_tag", "reject_only", "published_tag")
    fixture["clock_cases"](probe, required)
    fixture["synthetic_cases"](probe, required)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=("prepare", "worker", "verify-clock"))
    parser.add_argument("scratch", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--arm", choices=ARMS)
    parser.add_argument("--cpu", type=int, choices=(0, 2, 4, 6, 8, 10))
    parser.add_argument("--depth", type=int, default=12)
    parser.add_argument("--warm-drops", action="store_true")
    args = parser.parse_args()
    if args.mode == "prepare":
        prepare(args.scratch.resolve(), args.out.resolve())
    else:
        if args.cpu is not None:
            sys.path.insert(0, str(STUDY))
            from longer_trial import pin_cpu

            pin_cpu(args.cpu)
        os.environ["SAGE_NUMBA_CACHE"] = "0"
        directory = args.scratch.resolve() / args.arm
        if args.mode == "verify-clock":
            verify_clock(directory, args.arm)
        else:
            worker(directory, args.out.resolve(), args.arm, args.depth, args.warm_drops)


if __name__ == "__main__":
    main()

"""Preregister, run, and verify the longer paired Sage Net 4 trial."""

import argparse
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

import chess

from replication_openings import LINES as REPLICATION_LINES
from screen import (
    PINS,
    engine_hashes,
    openings as pilot_openings,
    prepare as prepare_engines,
    run as run_series,
    verify as verify_series,
)


CANDIDATE = "b4bedaff5d681f7513b32fe93fb221793172c3de"
TIMING = {"initial_ms": 30000, "increment_ms": 300, "max_ply": 600}
CPUS = (0, 2, 4, 6)
SERIES = "vs-pin"
LINES = (
    ("ruy-lopez-anti-marshall", "e4 e5 Nf3 Nc6 Bb5 a6 Ba4 Nf6 O-O Be7 Re1 b5 Bb3 O-O a4 Bb7 d3 d6 Nc3 Na5"),
    ("italian-pianissimo", "e4 e5 Nf3 Nc6 Bc4 Bc5 c3 Nf6 d3 d6 O-O O-O Re1 a6 Bb3 Ba7 h3"),
    ("scotch-mieses", "e4 e5 Nf3 Nc6 d4 exd4 Nxd4 Nf6 Nxc6 bxc6 e5 Qe7 Qe2 Nd5 c4 Ba6 b3 g6"),
    ("berlin-endgame", "e4 e5 Nf3 Nc6 Bb5 Nf6 O-O Nxe4 d4 Nd6 Bxc6 dxc6 dxe5 Nf5 Qxd8+ Kxd8 Nc3 Bd7 h3 h6"),
    ("sicilian-najdorf", "e4 c5 Nf3 d6 d4 cxd4 Nxd4 Nf6 Nc3 a6 Bg5 e6 f4 Be7 Qf3 Qc7 O-O-O Nbd7 g4 b5"),
    ("sicilian-sveshnikov", "e4 c5 Nf3 Nc6 d4 cxd4 Nxd4 Nf6 Nc3 e5 Ndb5 d6 Bg5 a6 Na3 b5 Nd5 Be7 Bxf6 Bxf6 c3 O-O"),
    ("french-winawer", "e4 e6 d4 d5 Nc3 Bb4 e5 c5 a3 Bxc3+ bxc3 Ne7 Qg4 O-O Bd3 Nbc6 Nf3 Ng6 O-O Qa5"),
    ("caro-kann-advance", "e4 c6 d4 d5 e5 Bf5 Nf3 e6 Be2 c5 Be3 Nc6 O-O cxd4 Nxd4 Nge7 f4"),
    ("qgd-exchange", "d4 d5 c4 e6 Nc3 Nf6 cxd5 exd5 Bg5 c6 e3 Be7 Bd3 Nbd7 Qc2 O-O Nf3 Re8"),
    ("slav-main", "d4 d5 c4 c6 Nf3 Nf6 Nc3 dxc4 a4 Bf5 e3 e6 Bxc4 Bb4 O-O Nbd7 Qe2 O-O e4 Bg6"),
    ("kings-indian-bayonet", "d4 Nf6 c4 g6 Nc3 Bg7 e4 d6 Nf3 O-O Be2 e5 O-O Nc6 d5 Ne7 b4 Nh5"),
    ("starter-grunfeld", None),
    ("english-reversed-sicilian", "c4 e5 Nc3 Nf6 Nf3 Nc6 g3 d5 cxd5 Nxd5 Bg2 Nb6 O-O Be7 d3 O-O Be3 Be6"),
    ("catalan-open", "d4 Nf6 c4 e6 g3 d5 Bg2 dxc4 Nf3 Be7 O-O O-O Qc2 a6 a4 Bd7 Qxc4 Bc6"),
    ("dutch-leningrad", "d4 f5 g3 Nf6 Bg2 g6 Nf3 Bg7 O-O O-O c4 d6 Nc3 Qe8 d5"),
    ("modern-benoni", "d4 Nf6 c4 c5 d5 e6 Nc3 exd5 cxd5 d6 Nf3 g6 g3 Bg7 Bg2 O-O O-O Re8"),
)


def make_plan(replication=False, *, clock_tag=False):
    replication = replication or clock_tag
    lines = REPLICATION_LINES if replication else LINES
    timing = {"initial_ms": 60000, "increment_ms": 500, "max_ply": 600} if replication else TIMING
    fen_by_name = dict(pilot_openings())
    positions = []
    for label, san in lines:
        if san is None:
            fen = fen_by_name[label]
        else:
            board = chess.Board()
            for move in san.split():
                board.push_san(move)
            fen = board.fen()
        board = chess.Board(fen)
        assert board.is_valid() and not board.is_game_over() and 0 < board.ply() < 24
        positions.append({"label": label, "fen": fen, "san": san})
    keys = {tuple(p["fen"].split()[:4]) for p in positions}
    assert len(keys) == len(lines)
    if replication:
        previous = [p for lane in make_plan()["lanes"].values() for p in lane]
        assert keys.isdisjoint(tuple(p["fen"].split()[:4]) for p in previous)
        assert keys.isdisjoint(tuple(fen.split()[:4]) for _, fen in pilot_openings())
    plan = dict(candidate=CANDIDATE, series=SERIES, timing=timing, games=2 * len(lines),
                stop=f"fixed {len(lines)} colour-swapped pairs; no early result-based stop or tuning",
                lanes={str(cpu): positions[i::len(CPUS)] for i, cpu in enumerate(CPUS)})
    if clock_tag:
        published = json.loads(Path(__file__).with_name("sources.json").read_bytes())
        plan.update(
            candidate="combination-clock",
            reference=CANDIDATE,
            clock_tag_source=PINS["tt-clock"],
            series="clock-tag",
            sources={name: published[name] for name in ("combination", "combination-clock")},
            assessment="descriptive paired strength and correctness screen",
        )
    return plan


def read_plan(plan_file):
    raw = plan_file.read_bytes()
    plan = json.loads(raw)
    assert plan == make_plan(replication=plan["games"] == 48,
                             clock_tag=plan["series"] == "clock-tag")
    return plan, hashlib.sha256(raw).hexdigest()


def check_sources(scratch, plan):
    manifest = json.loads((scratch / "sources.json").read_bytes())
    for variant, commit in (("baseline", PINS["baseline"]), ("combination", CANDIDATE)):
        for name, digest in manifest[variant].items():
            data = subprocess.check_output(["git", "show", f"{commit}:sage_epyc/{name}"])
            assert hashlib.sha256(data.replace(b"\r\n", b"\n")).hexdigest() == digest
    if plan["series"] == "clock-tag":
        assert all(manifest[name] == hashes for name, hashes in plan["sources"].items())
        for name, hashes in plan["sources"].items():
            assert engine_hashes(scratch / name / "sage_epyc") == hashes
        reference, tagged = (plan["sources"][name] for name in ("combination", "combination-clock"))
        assert reference.keys() == tagged.keys()
        assert {name for name in reference if reference[name] != tagged[name]} == {"zsearch.py"}


def pin_cpu(cpu):
    if sys.platform == "win32":
        from ctypes import c_size_t, c_void_p, windll

        if not windll.kernel32.SetProcessAffinityMask(c_void_p(-1), c_size_t(1 << cpu)):
            raise OSError(f"Could not pin logical CPU {cpu}")
    else:
        os.sched_setaffinity(0, {cpu})


def lane_plan(plan_file, cpu):
    plan, digest = read_plan(plan_file)
    return dict(series=plan["series"], timing=plan["timing"], sha256=digest,
                openings=[(p["label"], p["fen"]) for p in plan["lanes"][str(cpu)]])


def analyze(root, plan_file):
    actual, _ = read_plan(plan_file)
    replication = actual["games"] == 48
    lines = REPLICATION_LINES if replication else LINES
    lanes = [json.loads((root / f"cpu{cpu}/verification.json").read_text(encoding="utf-8"))
             for cpu in CPUS]
    outcomes, terms, features = Counter(), Counter(), Counter()
    pairs = {}
    for lane in lanes:
        outcomes.update(lane["outcomes"])
        terms.update(lane["terminations"])
        features.update(lane["features"])
        assert pairs.keys().isdisjoint(lane["pair_scores"])
        pairs.update(lane["pair_scores"])
    assert pairs.keys() == {name for name, _ in lines}
    assert sum(outcomes.values()) == actual["games"]
    assert all(len(scores) == 2 and None not in scores for scores in pairs.values())
    pair_points = {name: sum(pairs[name]) for name, _ in lines}
    pentanomial = {str(points): list(pair_points.values()).count(points)
                   for points in (0.0, 0.5, 1.0, 1.5, 2.0)}
    margins = [int(2 * (x - 1)) for x in pair_points.values() if x != 1]
    observed = abs(sum(margins))
    permutations = Counter({0: 1})
    for margin in margins:
        new = Counter()
        for score, count in permutations.items():
            new[score + margin] += count
            new[score - margin] += count
        permutations = new
    summary = dict(
        outcomes=outcomes, terminations=terms, features=features, pair_points=pair_points,
        pentanomial=pentanomial, candidate_points=sum(pair_points.values()),
        informative_pair_count=len(margins),
        paired_randomization_p_two_sided=(
            sum(count for x, count in permutations.items() if abs(x) >= observed)
            / permutations.total()
        ),
        calls=sum(lane["calls"] for lane in lanes),
        imports=sum(lane["imports"] for lane in lanes),
        import_min_ms=min(lane["import_min_ms"] for lane in lanes),
        import_max_ms=max(lane["import_max_ms"] for lane in lanes),
        max_call_ms=max(lane["max_call_ms"] for lane in lanes),
    )
    print(json.dumps(summary, sort_keys=True, indent=2))


def main():
    parser = argparse.ArgumentParser()
    subs = parser.add_subparsers(dest="action", required=True)
    setup = subs.add_parser("prepare")
    setup.add_argument("scratch", type=Path)
    setup.add_argument("out", type=Path)
    mode = setup.add_mutually_exclusive_group()
    mode.add_argument("--replication", action="store_true")
    mode.add_argument("--clock-tag", action="store_true")
    for action in ("run", "verify"):
        worker = subs.add_parser(action)
        worker.add_argument("scratch", type=Path)
        worker.add_argument("out", type=Path)
        worker.add_argument("cpu", type=int, choices=CPUS)
    summary = subs.add_parser("summary")
    summary.add_argument("out", type=Path)
    args = parser.parse_args()
    out = args.out.resolve()
    plan_file = out / "plan.json"
    if args.action == "prepare":
        plan = make_plan(replication=args.replication, clock_tag=args.clock_tag)
        scratch = args.scratch.resolve()
        prepare_engines(scratch)
        if args.replication or args.clock_tag:
            check_sources(scratch, plan)
        out.mkdir(parents=True)
        with plan_file.open("x", encoding="utf-8", newline="\n") as stream:
            print(json.dumps(plan, sort_keys=True, indent=2), file=stream)
        print(hashlib.sha256(plan_file.read_bytes()).hexdigest(), flush=True)
    elif args.action == "summary":
        analyze(out, plan_file)
    else:
        plan = lane_plan(plan_file, args.cpu)
        lane = out / f"cpu{args.cpu}"
        action = run_series if args.action == "run" else verify_series
        if args.action == "run":
            pin_cpu(args.cpu)
        action(args.scratch.resolve(), lane, plan["series"], plan=plan)


if __name__ == "__main__":
    main()

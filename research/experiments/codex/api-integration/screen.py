"""Prepare and replay the fixed Sage Net 4 public-API combination screen."""

import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import runpy
import shutil
import subprocess
import sys

import chess
import chess.pgn


PINS = {
    "baseline": "5df4e2f5bfe9abeb8fe37f190eafb56ff0614f38",
    "api-history": "bea877f4a6c8342d9f17a150e2e2d744366c99e9",
    "legal-ep": "bb98ccd25c64f2d1f53b042654f02d56bad59ccd",
    "qsearch-repetition": "20de47766de7f9e70ff6b63b6442323b7eb9e5bd",
    "tt-clock": "28d5a9b7ed29a3d59d52cf3da3e21e373dd24ef9",
    "api-pilot": "81af02c87e3dee30992ea53cce1f01f1f363d0dc",
}
SERIES = {
    "vs-pin": ("baseline", "combination"),
    "vs-repetition": ("qsearch-repetition", "combination"),
    "clock-tag": ("combination", "combination-clock"),
}
TC = {"initial_ms": 6000, "increment_ms": 100, "max_ply": 130}


def openings():
    ep = chess.Board()
    for uci in ("e2e4", "g8f6", "e4e5", "d7d5"):
        ep.push_uci(uci)
    assert ep.has_legal_en_passant()
    return (
        ("starter-grunfeld", "rnbqk2r/pp2ppbp/6p1/2p5/3PP3/2P1BN2/P4PPP/R2QKB1R b KQkq - 1 8"),
        ("legal-ep-opening", ep.fen()),
        ("rook-ending", "8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 w - - 4 35"),
        ("rule50-rooks", "8/2r3pk/1p1R3p/pP6/P7/5K1P/6P1/8 w - - 98 60"),
    )


def export_file(scratch, name, pin, repo_path):
    target = scratch / name
    target.write_bytes(subprocess.check_output(["git", "show", f"{PINS[pin]}:{repo_path}"]))
    return target


def pilot(scratch):
    return runpy.run_path(str(scratch / "qsearch_api_pilot.py"))


def normalized(path):
    return path.read_bytes().replace(b"\r\n", b"\n")


def engine_hashes(engine):
    return {p.name: hashlib.sha256(normalized(p)).hexdigest()
            for p in sorted(engine.glob("*.py"))}


def prepare(scratch):
    scratch.mkdir(parents=True)
    export_file(scratch, "qsearch_api_pilot.py", "api-pilot", "testing/qsearch_api_pilot.py")
    legacy = pilot(scratch)
    base = legacy["export"](PINS["baseline"], scratch / "baseline")
    rep = legacy["export"](PINS["qsearch-repetition"], scratch / "qsearch-repetition")
    combo = scratch / "combination/sage_epyc"
    shutil.copytree(rep, combo)
    for source in ("agent.py", "zengine.py"):
        export_file(combo, source, "api-history", f"sage_epyc/{source}")
    ep_board = export_file(scratch, "legal_ep_zboard.py", "legal-ep", "sage_epyc/zboard.py")
    rep_board, base_board = scratch / "rep_zboard.py", scratch / "base_zboard.py"
    for target, source in ((rep_board, rep / "zboard.py"), (base_board, base / "zboard.py")):
        target.write_bytes(normalized(source))
    # The two branches insert adjacent lines after the same state declaration.
    # Move the EP comment back after resolving the independent state insertion.
    ep_comment = b"# ST_EP holds a target only when the side to move can legally capture en passant.\n"
    ep_source = normalized(ep_board)
    assert ep_source.count(ep_comment) == 1
    ep_board.write_bytes(ep_source.replace(ep_comment, b""))
    merged = subprocess.check_output(["git", "merge-file", "-p", str(rep_board),
                                      str(base_board), str(ep_board)])
    state_end = b"MAX_PLY = 128\n"
    assert merged.count(state_end) == 1
    (combo / "zboard.py").write_bytes(merged.replace(state_end, ep_comment + state_end))
    merge_tools = export_file(scratch, "tt_prepare.py", "tt-clock",
                              "research/experiments/codex/tt-draw-context/prepare_trials.py")
    clock_src = export_file(scratch, "tt_zsearch.py", "tt-clock", "sage_epyc/zsearch.py")
    apply_clock = runpy.run_path(str(merge_tools))["clock_on_repetition"]
    tagged = scratch / "combination-clock/sage_epyc"
    shutil.copytree(combo, tagged)
    patched = apply_clock((combo / "zsearch.py").read_text(encoding="utf-8"),
                          (base / "zsearch.py").read_text(encoding="utf-8"),
                          clock_src.read_text(encoding="utf-8"))
    (tagged / "zsearch.py").write_text(patched, encoding="utf-8", newline="\n")
    for destination, pin, src in (
        ("api_history.py", "api-history", "testing/api_history.py"),
        ("ep_hash.py", "legal-ep", "testing/ep_hash.py"),
        ("qsearch_repetition.py", "qsearch-repetition", "testing/qsearch_repetition.py"),
        ("tt_draw_context.py", "tt-clock", "testing/tt_draw_context.py"),
    ):
        export_file(scratch, destination, pin, src)
    manifest = {name: engine_hashes(scratch / name / "sage_epyc")
                for name in ("baseline", "qsearch-repetition", "combination", "combination-clock")}
    (scratch / "sources.json").write_text(json.dumps(manifest, sort_keys=True, indent=2) + "\n")
    legacy["self_test"]()


def score(result, candidate_white):
    return {"1-0": float(candidate_white), "0-1": float(not candidate_white),
            "1/2-1/2": 0.5, "void": None}[result]


def game_order(series, opening_set, alternate):
    reference, candidate = SERIES[series]
    for pair, (label, fen) in enumerate(opening_set, 1):
        first = alternate and pair % 2 == 0
        for swap in (first, not first):
            names = {chess.WHITE: candidate if swap else reference,
                     chess.BLACK: reference if swap else candidate}
            yield pair, label, fen, names


def run(scratch, out, series, *, plan=None):
    legacy = pilot(scratch)
    manifest = json.loads((scratch / "sources.json").read_text())
    candidate = SERIES[series][1]
    paths = {name: scratch / name / "sage_epyc" for name in SERIES[series]}
    for name, engine in paths.items():
        assert engine_hashes(engine) == manifest[name]
        assert legacy["digest"](engine / "weights.npz") == legacy["NET"]
    out.mkdir(parents=True)
    opening_set = plan["openings"] if plan else openings()
    settings = plan["timing"] if plan else TC
    params = argparse.Namespace(**settings)
    order = list(game_order(series, opening_set, bool(plan)))
    with (out / "match.jsonl").open("x", encoding="utf-8") as raw, (
        out / "match.pgn"
    ).open("x", encoding="utf-8") as pgns:
        def record(**row):
            if row["event"] == "game":
                row["candidate_score"] = score(row["result"], row["white"] == candidate)
            print(json.dumps(row, sort_keys=True), file=raw, flush=True)

        record(event="setup", series=series, variants=SERIES[series], pins=PINS, **settings,
               openings=opening_set, games_planned=len(order), weights_sha256=legacy["NET"],
               plan_sha256=plan["sha256"] if plan else None,
               sources={n: manifest[n] for n in paths}, python=sys.version.split()[0],
               chess=chess.__version__, platform=sys.platform)
        for pair, label, fen, names in order:
            pgn, row = legacy["play"](params, paths, pair, names, fen, record)
            pgn.headers["Event"] = f"Sage Windows integration {series}"
            print(pgn, file=pgns, end="\n\n", flush=True)
            print(series, label, row["white"], row["result"], row["termination"],
                  row["played"], flush=True)


def verify(scratch, out, series, *, plan=None):
    legacy = pilot(scratch)
    candidate = SERIES[series][1]
    opening_set = plan["openings"] if plan else openings()
    settings = plan["timing"] if plan else TC
    order = list(game_order(series, opening_set, bool(plan)))
    with (out / "match.jsonl").open(encoding="utf-8") as stream, (
        out / "match.pgn"
    ).open(encoding="utf-8") as pgns:
        records = map(json.loads, stream)
        setup = next(records)
        assert setup["event"] == "setup" and setup["series"] == series and setup["pins"] == PINS
        assert setup["variants"] == list(SERIES[series]) and setup["games_planned"] == len(order)
        assert setup["openings"] == [list(row) for row in opening_set]
        assert all(setup[k] == v for k, v in settings.items())
        assert setup.get("plan_sha256") == (plan["sha256"] if plan else None)
        assert setup["weights_sha256"] == legacy["NET"]
        manifest = json.loads((scratch / "sources.json").read_text())
        assert all(manifest[n] == setup["sources"][n] for n in SERIES[series])
        terms, outcomes, features = Counter(), Counter(), Counter()
        pairs, elapsed, imports = defaultdict(list), [], []
        for pair, label, fen, names in order:
            accepted = {}
            for side in (chess.WHITE, chess.BLACK):
                row = next(records)
                assert (row["event"], row["pair"], row["colour"], row["engine"]) == (
                    "init", pair, chess.COLOR_NAMES[side], names[side])
                accepted[side] = row["accepted"]
                assert row["elapsed_ms"] >= 0
                if accepted[side]:
                    assert row["elapsed_ms"] <= 30000
                imports.append(row["elapsed_ms"])
            board = chess.Board(fen)
            clocks = dict.fromkeys(chess.COLORS, float(setup["initial_ms"]))
            failure = None
            row = next(records)
            while row["event"] == "move":
                assert all(accepted.values()) and legacy["end"](board, setup["max_ply"]) is None
                assert failure is None
                side = board.turn
                assert (row["pair"], row["white"], row["ply"], row["side"], row["engine"]) == (
                    pair, names[chess.WHITE], board.ply(), chess.COLOR_NAMES[side], names[side])
                assert row["before_ms"] == clocks[side] and row["elapsed_ms"] >= 0
                assert row["request"] == {"fen": board.fen(), "time_left_ms": int(clocks[side])}
                elapsed.append(row["elapsed_ms"])
                response = row["response"]
                move, failure = legacy["reply_move"](board, response, row["elapsed_ms"], clocks[side])
                if not response and row["failure"] in ("flag", "wire_failure"):
                    move, failure = None, row["failure"]
                assert row["failure"] == failure
                clocks[side] -= row["elapsed_ms"]
                if move is not None:
                    for feature in ("fallback", "tablebase"):
                        features[feature] += bool(response.get(feature))
                    features["legal_ep_available"] += board.has_legal_en_passant()
                    features["ep_played"] += board.is_en_passant(move)
                    features["positions_clock_at_least_98"] += board.halfmove_clock >= 98
                    board.push(move)
                    clocks[side] += setup["increment_ms"]
                assert abs(clocks[side] - row["after_ms"]) < 1e-8
                row = next(records)
            assert row["event"] == "game" and row["pair"] == pair and row["fen"] == fen
            assert (row["white"], row["black"]) == (names[chess.WHITE], names[chess.BLACK])
            assert (row["played"], row["absolute_ply"]) == (len(board.move_stack), board.ply())
            if not all(accepted.values()):
                result = "void" if not any(accepted.values()) else ("1-0" if accepted[chess.WHITE] else "0-1")
                expected = result, "init_failure"
            elif failure:
                expected = legacy["loss"](board, board.turn, failure), failure
            else:
                expected = legacy["end"](board, setup["max_ply"])
            assert (row["result"], row["termination"]) == expected
            points = score(row["result"], names[chess.WHITE] == candidate)
            assert row["candidate_score"] == points
            game = chess.pgn.read_game(pgns)
            assert game is not None and not game.errors and game.board().fen() == chess.Board(fen).fen()
            assert game.headers["Termination"] == row["termination"]
            assert game.headers["Result"] == ("*" if row["result"] == "void" else row["result"])
            assert (game.headers["White"], game.headers["Black"]) == (row["white"], row["black"])
            assert list(game.mainline_moves()) == board.move_stack
            terms[row["termination"]] += 1
            outcomes[{None: "void", 0.0: "loss", 0.5: "draw", 1.0: "win"}[points]] += 1
            pairs[label].append(points)
        assert next(records, None) is None and chess.pgn.read_game(pgns) is None
    print(json.dumps(dict(series=series, candidate=candidate, outcomes=outcomes, terminations=terms,
                          pair_scores=pairs, features=features, calls=len(elapsed),
                          imports=len(imports), max_call_ms=max(elapsed, default=0),
                          import_min_ms=min(imports), import_max_ms=max(imports)), sort_keys=True))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=("prepare", "run", "verify"))
    parser.add_argument("scratch", type=Path)
    parser.add_argument("--out", type=Path)
    parser.add_argument("--series", choices=SERIES)
    args = parser.parse_args()
    scratch = args.scratch.resolve()
    if args.mode == "prepare":
        prepare(scratch)
    elif args.out is None or args.series is None:
        parser.error("--out and --series are required")
    else:
        action = run if args.mode == "run" else verify
        action(scratch, args.out, args.series)

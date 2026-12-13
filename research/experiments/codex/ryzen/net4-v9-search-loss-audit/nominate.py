"""Find reproducible turning points in the archived 120+0.5 v9 games."""

from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import argparse
import ctypes
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

import chess
import chess.engine

ROOT = Path(__file__).resolve().parent
MATCH = ROOT.parent / "net4-pawn-key-v9-120p05" / "evidence"
STOCKFISH = ROOT.parent / "net4-search-scaling-inputs" / "stockfish" / "stockfish-windows-x86-64-avx2.exe"
ORACLE_SHA = "c86215fa1977d53b82ed854540a4c7b025be4cd042276c85ba3de53fb9118911"
CPUS = (0, 2, 4, 6, 8, 10)


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def write(path, value):
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, indent=2)
        stream.write("\n")


def pin(cpu):
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.SetProcessAffinityMask.argtypes = (ctypes.c_void_p, ctypes.c_size_t)
    if not kernel.SetProcessAffinityMask(ctypes.c_void_p(-1), 1 << cpu):
        raise ctypes.WinError(ctypes.get_last_error())


def load_games():
    summary = read(MATCH / "SUMMARY.json")
    assert summary["usable_as_strength_screen"] and summary["plan_sha256"] == sha(MATCH / "plan.json")
    games = {}
    for lane in summary["lanes"]:
        prefix = MATCH / f"cpu{lane['cpu']}"
        assert sha(prefix / "match.jsonl") == lane["hashes"]["match.jsonl"]
        verified = read(prefix / "verification.json")
        for game in verified["games"]:
            games[game["round"]] = {**game, "moves": []}
        with (prefix / "match.jsonl").open(encoding="utf-8") as stream:
            for row in map(json.loads, stream):
                if row["event"] == "move":
                    assert row["failure"] is None
                    games[row["pair"]]["moves"].append(row)
    return games


def sage_side(game):
    return "white" if game["white"] == game["arm"] else "black"


def freeze():
    games = load_games()
    losses = sorted(row["round"] for row in games.values() if row["score"] == 0)
    assert len(losses) == 21
    controls = []
    for result in (0.5, 1):
        for lost in losses:
            loss = games[lost]
            matched = sorted(game["round"] for game in games.values()
                             if (game["opening"], sage_side(game)) == (loss["opening"], sage_side(loss))
                             and game["score"] == result and game["arm"] != loss["arm"]
                             and len(game["moves"]) >= 24)
            for control in matched:
                if control not in controls:
                    controls.append(control)
    for game in sorted(games.values(), key=lambda row: row["round"]):
        if len(controls) >= 12:
            break
        if game["score"] and len(game["moves"]) >= 24 and game["round"] not in controls:
            controls.append(game["round"])
    assert len(controls) >= 12
    controls = controls[:12]
    assert sha(STOCKFISH) == ORACLE_SHA
    write(ROOT / "plan.json", dict(
        source=read(MATCH / "plan.json")["source"],
        raw_match_summary_sha256=sha(MATCH / "SUMMARY.json"),
        raw_match_plan_sha256=sha(MATCH / "plan.json"),
        harness_sha256=sha(Path(__file__)),
        stockfish_sha256=ORACLE_SHA, stockfish_threads=1, stockfish_hash_mib=64,
        losses=losses, controls=controls, host_cpus=CPUS,
        sage_turn_limit=36, screen_nodes=24_000, max_shortlist_per_game=4,
        shortlist=dict(min_best=-150, max_best=320, max_played=-65, min_gap=65),
        confirmation=dict(depths=[20, 22], min_best=-100, max_best=250, max_played=-100, min_gap=100),
        controls_selection="Counterpart of same opening and Sage colour under the other arm where available, "
                           "with at least 24 plies. Draws before wins, then fill in round order.",
        history="Stockfish sees the full played history from the referee's starting FEN. Score from Sage's perspective.",
        scope="First 36 Sage turns or game end, with the first four nominees checked in chronological order. "
              "Only the earliest confirmed turning point per game is retained. Counts are within this bounded screen.",
    ))


def oracle_search(engine, board, limit, move=None):
    engine.configure({"Clear Hash": None})
    roots = None if move is None else [move]
    info = engine.analyse(board, limit, root_moves=roots)
    first = info["pv"][0]
    if move is not None:
        assert first == move
    return dict(move=first.uci(), cp=info["score"].pov(board.turn).score(mate_score=10000),
                depth=info["depth"], nodes=info["nodes"], pv=[m.uci() for m in info["pv"]],
                bounded=bool(info.get("upperbound") or info.get("lowerbound")))


def qualifies(best, played, rule):
    return (rule["min_best"] <= best <= rule["max_best"] and played <= rule["max_played"]
            and best - played >= rule["min_gap"])


def scan_game(engine, plan, game):
    board = chess.Board(game["fen"])
    sage_turns = 0
    rows = []
    nominees = []
    limit = chess.engine.Limit(nodes=plan["screen_nodes"])
    for row in game["moves"]:
        played = chess.Move.from_uci(row["response"]["move"])
        assert played in board.legal_moves and board.fen() == row["request"]["fen"]
        if row["engine"] == game["arm"]:
            sage_turns += 1
            if sage_turns > plan["sage_turn_limit"]:
                break
            if not row["response"].get("tablebase") and row["response"]["depth"] > 0:
                best = oracle_search(engine, board, limit)
                result = dict(sage_turn=sage_turns, ply=row["ply"], fen=board.fen(), played=played.uci(), best=best)
                rows.append(result)
                rule = plan["shortlist"]
                if best["move"] != played.uci() and rule["min_best"] <= best["cp"] <= rule["max_best"]:
                    grade = oracle_search(engine, board, limit, played)
                    result["played_screen"] = grade
                    if qualifies(best["cp"], grade["cp"], rule):
                        nominees.append((board.copy(stack=True), row, result))
        board.push(played)

    confirmations = []
    for board, historical, result in nominees[:plan["max_shortlist_per_game"]]:
        played = chess.Move.from_uci(result["played"])
        best = chess.Move.from_uci(result["best"]["move"])
        rule = plan["confirmation"]
        grades = {}
        for depth in rule["depths"]:
            by_move = [oracle_search(engine, board, chess.engine.Limit(depth=depth), move)
                       for move in (best, played)]
            assert all(entry["depth"] == depth and not entry["bounded"] for entry in by_move)
            grades[depth] = dict(preferred=by_move[0], played=by_move[1])
        confirmed = all(qualifies(scores["preferred"]["cp"], scores["played"]["cp"], rule)
                        for scores in grades.values())
        entry = dict(ply=result["ply"], history_root=game["fen"],
                     history_uci=[m.uci() for m in board.move_stack],
                     historical=historical, grades=grades, confirmed=confirmed)
        confirmations.append(entry)
        if confirmed:
            break
    return dict(round=game["round"], opening=game["opening"], score=game["score"],
                arm=game["arm"], colour=sage_side(game), rows=rows,
                nominee_count=len(nominees), confirmations=confirmations)


def worker(lane):
    pin(CPUS[lane])
    plan = read(ROOT / "plan.json")
    assert plan["harness_sha256"] == sha(Path(__file__)) and sha(STOCKFISH) == plan["stockfish_sha256"]
    assert plan["raw_match_summary_sha256"] == sha(MATCH / "SUMMARY.json")
    games = load_games()
    res = []
    with chess.engine.SimpleEngine.popen_uci(str(STOCKFISH), cwd=STOCKFISH.parent, timeout=90) as engine:
        engine.configure({"Threads": plan["stockfish_threads"], "Hash": plan["stockfish_hash_mib"]})
        for game in (plan["losses"] + plan["controls"])[lane::len(CPUS)]:
            result = scan_game(engine, plan, games[game])
            res.append(result)
            print(game, len(result["rows"]), result["nominee_count"],
                  bool(result["confirmations"] and result["confirmations"][-1]["confirmed"]), flush=True)
        write(ROOT / "raw" / f"scan-{lane}.json",
              dict(cpu=CPUS[lane], engine=engine.id, plan_sha=sha(ROOT / "plan.json"), games=res))


def run():
    def child(lane):
        with (ROOT / "raw" / f"scan-{lane}.log").open("xb") as log:
            subprocess.run([sys.executable, "-B", str(Path(__file__)), "worker", str(lane)],
                           cwd=ROOT, stdout=log, stderr=log, check=True, creationflags=subprocess.CREATE_NO_WINDOW)
    with ThreadPoolExecutor(max_workers=len(CPUS)) as pool:
        list(pool.map(child, range(len(CPUS))))

    all_games = []
    for lane, cpu in enumerate(CPUS):
        rows = read(ROOT / "raw" / f"scan-{lane}.json")
        assert rows["cpu"] == cpu and sha(ROOT / "plan.json") == rows["plan_sha"]
        all_games.extend(rows["games"])
    losses = [game for game in all_games if game["score"] == 0]
    controls = [game for game in all_games if game["score"] > 0]
    plan = read(ROOT / "plan.json")
    assert sorted(game["round"] for game in losses) == sorted(plan["losses"])
    assert sorted(game["round"] for game in controls) == sorted(plan["controls"])
    cases = []
    groups = {}
    for group, games in (("loss", losses), ("control", controls)):
        for game in sorted(games, key=lambda row: row["round"]):
            confirmations = game["confirmations"]
            if confirmations and confirmations[-1]["confirmed"]:
                identity = {name: game[name] for name in ("round", "opening", "arm", "colour")}
                cases.append(dict(group=group, **identity, **confirmations[-1]))
        groups[group] = dict(games=len(games), screened_moves=sum(len(row["rows"]) for row in games),
                             games_with_shortlist=sum(row["nominee_count"] > 0 for row in games),
                             games_with_confirmed_case=sum(row["group"] == group for row in cases))
    write(ROOT / "nomination.json", dict(groups=groups, cases=cases))
    print(json.dumps(groups, indent=2), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=("freeze", "run", "worker"))
    parser.add_argument("lane", type=int, nargs="?")
    args = parser.parse_args()
    if args.command == "worker":
        worker(args.lane)
    elif args.command == "freeze":
        freeze()
    else:
        run()

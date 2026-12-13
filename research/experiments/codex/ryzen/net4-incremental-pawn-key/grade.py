"""Grade changed equal-time moves on both oracle depths."""

import argparse
from collections import Counter
from contextlib import ExitStack
from pathlib import Path
import statistics
import subprocess
import sys

import chess
import chess.engine

from bench import ARMS, CPUS, ROOT, arm_for, pin, read, sha, write


def timed_rows():
    runs = {arm: {} for arm in ARMS}
    cases = read("timed-cases.json")
    plan = read("plan.json")
    assert plan["timed_cases_sha256"] == sha(ROOT / "timed-cases.json")
    for phase in range(2):
        for lane, cpu in enumerate(CPUS):
            batch = read(f"raw/timed-{phase}-{lane}.json")
            arm = arm_for(lane, phase)
            assert batch["plan_sha256"] == sha(ROOT / "plan.json")
            assert batch["arm"] == arm and batch["cpu"] == cpu
            for row in batch["rows"]:
                index = row["index"]
                assert index not in runs[arm] and index % len(CPUS) == lane
                runs[arm][index] = row
    assert all(set(rows) == set(range(len(cases))) for rows in runs.values())
    return cases, runs


def restore_board(case):
    prefix = case["prefix"]
    target = case["fen"]
    board = chess.Board(prefix[0] if prefix else target)
    for fen in [*prefix[1:], target] if prefix else ():
        expected = chess.Board(fen).fen()
        matches = []
        for move in list(board.legal_moves):
            board.push(move)
            if board.fen() == expected:
                matches.append(move)
            board.pop()
        assert len(matches) == 1, (fen, matches)
        board.push(matches[0])
    assert board.fen() == chess.Board(target).fen()
    return board


def score_lane(stockfish, lane):
    pin(lane)
    plan = read("equal-time-plan.json")
    cases, runs = timed_rows()
    rows = []
    with chess.engine.SimpleEngine.popen_uci(str(stockfish), cwd=stockfish.parent, timeout=90) as engine:
        engine.configure({"Threads": plan["stockfish_threads"], "Hash": plan["stockfish_hash_mib"]})
        for index in range(lane, len(cases), len(CPUS)):
            case = cases[index]
            old, new = (runs[arm][index] for arm in ARMS)
            result = dict(index=index, group=case["group"], game=case["game"], pin=old["move"],
                          candidate=new["move"], scores={}, differences=[], grade="same")
            if old["move"] != new["move"]:
                board = restore_board(case)
                for arm, played in (("pin", old["move"]), ("candidate", new["move"])):
                    move = chess.Move.from_uci(played)
                    scores = {}
                    for depth in plan["stockfish_depths"]:
                        engine.configure({"Clear Hash": None})
                        info = engine.analyse(board, chess.engine.Limit(depth=depth), root_moves=[move])
                        assert info["depth"] == depth and info["pv"][0] == move
                        assert not (info.get("upperbound") or info.get("lowerbound"))
                        score = info["score"].pov(board.turn)
                        scores[depth] = dict(cp=score.score(mate_score=10000), mate=score.mate(),
                                             nodes=info["nodes"], pv=[m.uci() for m in info["pv"]])
                    result["scores"][arm] = scores
                scores = result["scores"]
                differences = [scores["candidate"][d]["cp"] - scores["pin"][d]["cp"]
                               for d in plan["stockfish_depths"]]
                threshold = plan["meaningful_cp"]
                result["differences"] = differences
                result["grade"] = ("better" if min(differences) >= threshold else
                                   "worse" if max(differences) <= -threshold else "inconclusive")
            rows.append(result)
        write(f"raw/oracle-{lane}.json", dict(engine=engine.id, rows=rows, cpu=CPUS[lane],
                                            plan=sha(ROOT / "equal-time-plan.json")))


def run(stockfish):
    assert sha(stockfish) == read("equal-time-plan.json")["stockfish_sha256"]
    with ExitStack() as stack:
        jobs = []
        for lane in range(len(CPUS)):
            command = [sys.executable, "-B", str(ROOT / "grade.py"), str(stockfish), "--lane", str(lane)]
            log = stack.enter_context((ROOT / f"raw/oracle-{lane}.log").open("xb"))
            jobs.append(subprocess.Popen(command, cwd=ROOT, stdout=log, stderr=subprocess.STDOUT,
                                         creationflags=subprocess.CREATE_NO_WINDOW))
        print(f"Started Stockfish grading on {len(jobs)} lanes", flush=True)
        exitcodes = [job.wait() for job in jobs]
        assert exitcodes == [0] * len(jobs), exitcodes
    rows = []
    for lane in range(len(CPUS)):
        result = read(f"raw/oracle-{lane}.json")
        assert result["plan"] == sha(ROOT / "equal-time-plan.json") and result["cpu"] == CPUS[lane]
        rows.extend(result["rows"])
    rows.sort(key=lambda row: row["index"])
    cases, runs = timed_rows()
    assert [row["index"] for row in rows] == list(range(len(cases)))
    counts = {"all": dict(Counter(row["grade"] for row in rows))}
    for group in ("loss", "control"):
        counts[group] = dict(Counter(row["grade"] for row in rows if row["group"] == group))
    depth_delta = [runs["candidate"][i]["depth"] - runs["pin"][i]["depth"] for i in range(len(cases))]
    node_changes = [100 * (runs["candidate"][i]["nodes"] / runs["pin"][i]["nodes"] - 1) for i in range(len(cases))]
    timing = dict(depth_delta=dict(Counter(depth_delta)), median_node_pct=statistics.median(node_changes),
                  stopped={arm: sum(row["stopped"] for row in arm_rows.values()) for arm, arm_rows in runs.items()},
                  partial={arm: sum(row["partial"] for row in arm_rows.values()) for arm, arm_rows in runs.items()})
    write("move-quality.json", dict(counts=counts, timing=timing, cases=rows))
    print(counts, timing, flush=True)


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("stockfish", type=Path)
    cli.add_argument("--lane", type=int)
    args = cli.parse_args()
    if args.lane is None:
        run(args.stockfish.resolve())
    else:
        score_lane(args.stockfish.resolve(), args.lane)

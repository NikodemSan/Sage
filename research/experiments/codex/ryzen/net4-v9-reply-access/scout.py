"""Frozen scouting and independent grading of the archived London v9 matches."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
sys.path.insert(1, str(ROOT.parent / "net4-v9-search-loss-audit"))
import nominate as prior
from nominate import CPUS, STOCKFISH, chess, oracle_search, pin, read, sha, write

ARCHIVES = {
    "earlier": ROOT.parent / "net4-pawn-key-v9-120p05" / "evidence",
    "fresh": ROOT.parent / "net4-occupancy-v9-120p05" / "evidence",
}
DEPTHS = (20, 22)


def games(archive):
    prior.MATCH = ARCHIVES[archive]
    return prior.load_games()


def freeze():
    splits = {}
    schedule = [[] for _ in CPUS]
    for archive, path in ARCHIVES.items():
        rows = games(archive)
        losses = [g for g in rows.values() if g["score"] == 0]
        used = set()
        controls = []
        for score in (1, .5):
            options = sorted((g for g in rows.values() if g["score"] == score and len(g["moves"]) >= 64),
                             key=lambda g: (g["white"] != g["arm"], g["round"]))
            for side in (True, False):
                slots = 0
                for g in options:
                    if (g["white"] == g["arm"]) == side and g["opening"] not in used:
                        used.add(g["opening"])
                        controls.append(g)
                        slots += 1
                        if slots == 2:
                            break
                assert slots == 2
        for g in [*losses, *controls]:
            index = min(range(len(CPUS)), key=lambda i: len(schedule[i]))
            schedule[index].append([archive, g["round"], g["score"] > 0])
        splits[archive] = dict(plan=sha(path / "plan.json"), summary=sha(path / "SUMMARY.json"),
                               total=len(rows), losses=len(losses), controls=len(controls))
    assert sha(STOCKFISH) == prior.ORACLE_SHA
    write(ROOT/"plan.json", dict(archives=splits, schedule=schedule, oracle=sha(STOCKFISH), cpus=CPUS,
                                 harness=sha(Path(__file__)), reused_harness=sha(Path(prior.__file__)), max_turn=56,
                                 nodes=16000, depths=DEPTHS, controls_turns=[12, 24, 32],
                                 loss_nomination="Book through Sage turn 56. Scout first three and up to two largest distinct gaps. "
                                 "D20/D22: preferred >= -100 and <= 250, played <= -60, gap >= 70 at both depths.",
                                 controls="Two each per colour for wins and draws in each archive, distinct opening per archive. "
                                 "Choose first of own turns 12,24,32 with played move within 30 cp at both depths and still playable.",
                                 gradual="Track score trajectories for slow declines separately; finite-depth scout values only."))


def scout(sf, p, game, control):
    board = chess.Board(game["fen"])
    turn = 0
    scored = []
    nominations = []
    for row in game["moves"]:
        assert board.fen() == row["request"]["fen"]
        move = chess.Move.from_uci(row["response"]["move"])
        if row["engine"] == game["arm"]:
            turn += 1
            if turn > p["max_turn"]:
                break
            if (not control or turn in p["controls_turns"]) and row["response"]["depth"] >= 8:
                limit = chess.engine.Limit(nodes=p["nodes"])
                best = oracle_search(sf, board, limit)
                played = best if best["move"] == move.uci() else oracle_search(sf, board, limit, move)
                gap = best["cp"] - played["cp"]
                scored.append(dict(turn=turn, ply=row["ply"], best=best["cp"], played=played["cp"], gap=gap))
                if control or (-155 <= best["cp"] <= 320 and played["cp"] <= -45 and gap >= 48):
                    nominations.append((board.copy(stack=True), row, best, gap, turn))
        board.push(move)
    if not control:
        first = nominations[:3]
        remaining = sorted(nominations[3:], key=lambda x: (-x[3], x[4]))
        nominations = [*first, *remaining[:2]]
    confirmed = []
    reviewed = []
    for board, row, scout_best, gap, turn in nominations:
        played = chess.Move.from_uci(row["response"]["move"])
        preferred = chess.Move.from_uci(scout_best["move"])
        grades = {}
        for depth in p["depths"]:
            limit = chess.engine.Limit(depth=depth)
            best = oracle_search(sf, board, limit, preferred)
            actual = best if played == preferred else oracle_search(sf, board, limit, played)
            assert not best["bounded"] and not actual["bounded"]
            grades[depth] = dict(best=best, played=actual)
        reliable = all(-100 <= x["best"]["cp"] <= 250 and x["played"]["cp"] <= -60 and
                       x["best"]["cp"] - x["played"]["cp"] >= 70 for x in grades.values())
        sound = all(x["best"]["cp"] >= -100 and x["played"]["cp"] >= -120 and
                    abs(x["best"]["cp"] - x["played"]["cp"]) <= 30 for x in grades.values())
        case = dict(turn=turn, ply=row["ply"], grades=grades, fen=board.fen(),
                    prefix=[m.uci() for m in board.move_stack], logged=row, confirmed=sound if control else reliable)
        reviewed.append(case)
        if case["confirmed"]:
            confirmed.append(case)
            break
    return dict(round=game["round"], opening=game["opening"], arm=game["arm"], score=game["score"],
                control=control, scored=scored, reviewed=reviewed, cases=confirmed)


def worker(lane):
    p = read(ROOT/"plan.json")
    pin(CPUS[lane])
    assert p["harness"]==sha(Path(__file__)) and p["reused_harness"]==sha(Path(prior.__file__))
    assert p["oracle"]==sha(STOCKFISH)
    all_games = {archive:games(archive) for archive in ARCHIVES}
    for archive,path in ARCHIVES.items():
        assert p["archives"][archive]["plan"]==sha(path/"plan.json")
        assert p["archives"][archive]["summary"]==sha(path/"SUMMARY.json")
    with chess.engine.SimpleEngine.popen_uci(str(STOCKFISH), cwd=STOCKFISH.parent, timeout=120) as sf:
        sf.configure({"Threads":1, "Hash":64})
        results = []
        for archive, number, control in p["schedule"][lane]:
            row = scout(sf, p, all_games[archive][number], control)
            row["archive"]=archive
            results.append(row)
            print(archive, number, row["opening"], len(row["scored"]), len(row["reviewed"]), bool(row["cases"]), flush=True)
        write(ROOT/"raw"/f"scout-{lane}.json", dict(lane=lane, plan=sha(ROOT/"plan.json"), games=results))


def run():
    def lane(index):
        with (ROOT/"raw"/f"scout-{index}.log").open("xb") as log:
            subprocess.run([sys.executable,"-B",str(Path(__file__)),"worker",str(index)], cwd=ROOT, check=True,
                           stdout=log,stderr=log,creationflags=subprocess.CREATE_NO_WINDOW)
    with ThreadPoolExecutor(max_workers=len(CPUS)) as pool:
        list(pool.map(lane,range(len(CPUS))))
    all_games = []
    for index in range(len(CPUS)):
        result=read(ROOT/"raw"/f"scout-{index}.json")
        assert result["plan"]==sha(ROOT/"plan.json")
        all_games.extend(result["games"])
    cases=[]
    used=set()
    for g in sorted(all_games,key=lambda g:(g["control"],g["archive"]!="fresh",g["round"])):
        if not g["cases"] or (g["opening"],g["control"]) in used:
            continue
        used.add((g["opening"],g["control"]))
        case,=g["cases"]
        cases.append({**{k:g[k] for k in ("round","opening","arm","score","archive","control")},**case})
    write(ROOT/"cases.json",dict(plan=sha(ROOT/"plan.json"),games=len(all_games),moves=sum(len(g["scored"]) for g in all_games),
                                 cases=cases))
    for case in cases:
        print(case["archive"],case["round"],case["opening"],case["ply"],case["control"],flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("mode",choices=["freeze","run","worker"])
    p.add_argument("lane",type=int,nargs="?")
    args=p.parse_args()
    if args.mode=="worker":
        worker(args.lane)
    elif args.mode=="freeze":
        freeze()
    else:
        run()

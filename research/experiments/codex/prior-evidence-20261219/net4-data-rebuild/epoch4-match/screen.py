"""Fixed-size epoch-four vs Net 4 strength screen on two Windows machines."""
from collections import Counter
from pathlib import Path
import json
import random
import shutil
import sys
import uuid

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent / "two-pc" / "src"))
from verify_return import APP, link, replay, runner
from openings import LINES
import chess
import referee

OUT = ROOT / "desktop"
REMOTE = ROOT / "thinkpad"
MODEL = ROOT.parent / "fast/run/epoch-4.npz"
WEIGHT = "e6ddee59172260668b4bb16c4a2ec58bb2e718eb93fb973739431511354b3194"
CPUS = [0, 2, 4, 6, 8, 10]
HOME = link.home_for("desktop")


def pair(index, candidate_first):
    name, line = LINES[index]
    board = chess.Board()
    for token in line.split():
        board.push_san(token)
    assert board.is_valid() and board.ply() == 16 and board.outcome(claim_draw=True) is None
    games = []
    for offset in range(2):
        white, black = ("candidate", "pin") if candidate_first != bool(offset) else ("pin", "candidate")
        games.append(dict(round=2*index+offset+1, opening=name, san=line, fen=board.fen(),
                          arm="candidate", white=white, black=black))
    return games


def freeze():
    pin = link.read_json(APP / "engine-manifest.json")
    assert pin["pin"] == referee.BASE and pin["files"]["weights.npz"] == referee.NET
    assert runner.manifest(APP / "engine", pin["files"]) == pin["files"]
    assert link.digest(MODEL) == WEIGHT
    files = {}
    for arm in runner.ARMS:
        target = ROOT / "engines" / arm
        shutil.copytree(APP / "engine", target)
        if arm == "candidate":
            shutil.copyfile(MODEL, target / "weights.npz")
        files[arm] = runner.manifest(target, pin["files"])
    assert files["candidate"] == {**files["pin"], "weights.npz": WEIGHT}
    assert len(LINES) == 36
    indices = list(range(1, 36))  # Opening zero was used in the transport test.
    random.Random(151226).shuffle(indices)
    schedule = {str(cpu): [] for cpu in CPUS}
    for row, opening in enumerate(indices[:24]):
        block, lane = divmod(row, 6)
        schedule[str(CPUS[lane])].extend(pair(opening, (lane + block) % 2 == 0))
    jobs = {}
    for opening in indices[24:28]:
        identifier = uuid.uuid4().hex
        jobs[identifier] = dict(id=identifier, kind="pair", model=WEIGHT, opening=opening)
    assert len({pair(i, True)[0]["fen"] for i in indices[:28]}) == 28
    plan = dict(source=pin["pin"], weights={"pin":referee.NET,"candidate":WEIGHT}, files=files,
                harness=runner.manifest(APP, runner.HARNESS), dependencies=runner.versions(),
                entry_sha256=link.digest(Path(__file__)), timing=dict(initial_ms=120000, increment_ms=500, max_ply=600),
                import_limit_ms=30000, threads=1, tt_mib_per_engine=128, lanes=CPUS, schedule=schedule,
                thinkpad_jobs=jobs, selection="TWIC1600 existing suite, exclude transport start and shuffle seed 151226.",
                stop="Fixed 24 opening pairs on desktop, four disjoint secondary ThinkPad pairs. No score-based stopping.",
                assessment="Primary desktop paired score, 20000 bootstrap replicates seed 12122026. Advance for independent confirmation at >=52% and lower 95% >50%, clean replay and no player faults. Laptop descriptive only. No promotion.")
    OUT.mkdir()
    REMOTE.mkdir()
    runner.json_file(OUT / "plan.json", plan)
    runner.validate(ROOT / "engines", OUT)
    print(link.digest(OUT / "plan.json"), indices[:28])


def submit(plan):
    model = HOME / "jobs/models" / (WEIGHT + ".npz")
    if not model.exists():
        shutil.copyfile(MODEL, model)
    assert link.digest(model) == WEIGHT
    for job, data in plan["thinkpad_jobs"].items():
        dest = HOME / "jobs" / (job + ".json")
        if dest.exists():
            assert link.read_json(dest) == data
        else:
            link.publish_json(dest, data)
        print(job, data["opening"])


def summarize(games):
    assert len(games) == len({g["round"] for g in games})
    assert len(games) == 2 * len({g["fen"] for g in games})
    for first, second in zip(games[::2], games[1::2]):
        assert first["fen"] == second["fen"] and first["white"] == second["black"]
    counts = Counter(g["termination"] for g in games)
    scores = [g["score"] for g in games]
    output = dict(games=len(games), wdl=[scores.count(s) for s in (1, .5, 0)], terminations=counts)
    if counts["init_failure"] or counts["wire_failure"] or None in scores:
        return dict(output, usable=False)
    pairs = [(a+b)/2 for a,b in zip(scores[::2],scores[1::2])]
    output.update(usable=True, score=sum(pairs)/len(pairs), pair_scores=pairs)
    if len(pairs)==24:
        rng = random.Random(12122026)
        samples = sorted(sum(rng.choices(pairs,k=24))/24 for _ in range(20000))
        output["paired_95"] = [samples[500],samples[19499]]
        faults = {"malformed_move","engine_exception","illegal_move","flag"}
        output["advance"] = output["score"] >= .52 and samples[500] > .5 and not faults.intersection(counts)
    return output


def collect(plan):
    games = []
    for job, request in plan["thinkpad_jobs"].items():
        where = HOME / "results"
        receipt = where / (job + ".json")
        file = where / (job + ".zip")
        if not receipt.exists():
            continue
        assert link.read_json(HOME / "jobs" / (job + ".json")) == request
        result = link.read_json(receipt)
        if result["status"] == "failed":
            raise RuntimeError(result)
        if not file.exists():
            continue
        checked = replay(HOME, job)
        from zipfile import ZipFile
        with ZipFile(file) as archive:
            returned = json.loads(archive.read("plan.json"))
        for key in ("timing","weights","files","dependencies","harness","source","import_limit_ms","tt_mib_per_engine","threads"):
            assert returned[key] == plan[key], key
        opening = request["opening"]
        assert returned["schedule"] == {"0":pair(opening, opening%2 == 0)}
        for item in (file,receipt):
            saved = REMOTE / item.name
            if not saved.exists():
                shutil.copyfile(item,saved)
            assert link.digest(saved) == link.digest(item)
        link.publish_json(REMOTE / (job + ".replay.json"), checked)
        games.extend(checked["outcomes"])
    print(len(games), "ThinkPad games replayed")
    if len(games) == 8:
        link.publish_json(REMOTE / "SUMMARY.json", summarize(games))


def main():
    mode = sys.argv[1]
    if mode == "freeze":
        freeze()
        return
    plan = link.read_json(OUT / "plan.json")
    assert plan["entry_sha256"] == link.digest(Path(__file__))
    if mode == "submit":
        submit(plan)
    elif mode == "collect":
        collect(plan)
    elif mode == "summary":
        games = []
        for cpu in CPUS:
            verified = link.read_json(OUT / f"cpu{cpu}/verification.json")
            assert len(verified["games"]) == 8
            games.extend(verified["games"])
        print(json.dumps(summarize(games), indent=2))
    else:
        assert mode in ("run","verify")
        referee.NETWORKS = plan["weights"]
        getattr(runner,mode)(Path(sys.argv[2]), Path(sys.argv[3]), int(sys.argv[4]))


if __name__ == "__main__":
    main()

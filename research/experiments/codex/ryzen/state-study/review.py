"""Build or check the combined game file, decision table and opening sensitivities."""
import csv
from io import StringIO
import json
from pathlib import Path
import re
from statistics import mean
import sys

root = Path(__file__).resolve().parent
blind = root / "net4-state-blind"


def check_or_write(name, data):
    path = root / name
    if "--build" in sys.argv:
        path.write_bytes(data)
    else:
        assert path.read_bytes() == data, name


def combine():
    rounds = {}
    for pgn in (root / "net4-scale812-match/evidence").glob("cpu*/match.pgn"):
        for game in re.split(rb"(?m)(?=^\[Event )", pgn.read_bytes()):
            if not game.strip():
                continue
            number = int(re.search(rb'\[Round "(\d+)"\]', game)[1])
            assert number not in rounds
            rounds[number] = game.strip().replace(b"\r\n", b"\n")
    assert sorted(rounds) == list(range(1, 97))
    check_or_write("games.pgn", b"".join(rounds[i] + b"\n\n" for i in sorted(rounds)))


def table():
    starts = {g["id"]: g for g in json.loads((blind / "starts.json").read_bytes())}
    before = json.loads((blind / "interruption.json").read_bytes())["before"]
    pauses = {(i, p + 1) for i, p, _ in before.values()}
    data = json.loads((blind / "scored.json").read_bytes())
    assert len({x["key"] for x in data}) == len(data) == 679
    buffer = StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow("key eco ply fen predicted forced order pause_crossed ordinary fresh depth_W depth_F nodes_W nodes_F ms_W ms_F sf_W sf_F delta_clipped regraded refined_W refined_F refined_delta".split())
    for x in sorted(data, key=lambda x: (x["id"], x["p"])):
        row = [x["key"], starts[x["id"]]["eco"], x["p"], x["fen"], x["predicted"],
               x["forced"], x["order"], (x["id"], x["p"]) in pauses]
        row.extend(x["choices"][arm] for arm in "WF")
        row.extend(x["details"][arm][k] for k in ["depth", "nodes", "ms"] for arm in "WF")
        for stage in ["main", "refined"]:
            if stage == "refined":
                row.append(x["deep"])
            values = x["grades"][stage]
            assert bool(values) == x["diff"]
            row.extend(values.get(arm, "") for arm in "WF")
            row.append(x[stage])
        writer.writerow(row)
    check_or_write("decisions.csv", buffer.getvalue().encode())
    return data


def sensitivity(data):
    groups = {i: [x for x in data if x["id"] == i] for i in range(36)}
    results = {}
    for stage in ["main", "refined"]:
        for policy in ["always", "unexpected_only"]:
            values = {i: mean(0 if policy == "unexpected_only" and x["predicted"]
                              else x[stage] for x in rows) for i, rows in groups.items()}
            omitted = {i: mean(v for j, v in values.items() if i != j) for i in values}
            label = stage + "_" + policy
            results[label] = dict(mean_cp=mean(values.values()), by_opening=values,
                                  without_opening=omitted)
            print(label, "mean %.3f, leave-one-out %.3f to %.3f, positive %d/36" %
                  (mean(values.values()), min(omitted.values()), max(omitted.values()),
                   sum(v > 0 for v in values.values())))
    check_or_write("sensitivity.json", (json.dumps(results, indent=2) + "\n").encode())


if __name__ == "__main__":
    combine()
    sensitivity(table())

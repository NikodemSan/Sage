"""Summarize aligned TT timings and separate counter runs from JSONL."""

import argparse
from collections import defaultdict
import json
from pathlib import Path
from statistics import median


REFERENCES = {
    "base": "base",
    "clock": "base",
    "repetition": "base",
    "repetition-clock": "repetition",
    "repetition-reset": "repetition-clock",
    "repetition-fingerprint": "repetition-clock",
}
COUNTERS = ("board_hits", "moves_available", "raw_available", "score_flags", "direct_cutoffs")


def read(path):
    with path.open(encoding="utf-8") as stream:
        return [json.loads(line) for line in stream]


def rounds(rows):
    result = defaultdict(dict)
    for row in rows:
        assert row["case"] not in result[row["round"]]
        result[row["round"]][row["case"]] = row
    assert result and all(len(positions) == 23 for positions in result.values())
    return result


def totals(groups, key):
    return {r: sum(pos[key] for pos in rows.values()) for r, rows in groups.items()}


def paired(values, reference):
    assert values.keys() == reference.keys()
    delta = [100 * (value / reference[r] - 1) for r, value in values.items()]
    return {"median": round(median(delta), 3), "low": round(min(delta), 3),
            "high": round(max(delta), 3)}


def metadata(name, raw):
    header, *samples = read(raw / f"{name}-paired.jsonl")
    return header, samples


def summary(raw):
    records = {name: metadata(name, raw) for name in REFERENCES}
    work = {name: rounds(rows) for name, (_, rows) in records.items()}
    elapsed = {name: totals(groups, "seconds") for name, groups in work.items()}
    nodes = {name: totals(groups, "nodes") for name, groups in work.items()}
    result = {}
    for name, ref in REFERENCES.items():
        header = records[name][0]
        _, *counter_rows = read(raw / f"{name}-counts.jsonl")
        counted = rounds(counter_rows)
        scores, moves = set(), set()
        assert len(counted) == 1
        for r, group in work[name].items():
            comparison = work[ref][r]
            assert group.keys() == comparison.keys() == counted[1].keys()
            for case, row in group.items():
                control = comparison[case]
                assert row["depth"] == control["depth"] == 11 and row["fen"] == control["fen"]
                assert all(row[item] == counted[1][case][item] for item in ("nodes", "move", "score"))
                if row["score"] != control["score"]:
                    scores.add(case)
                if row["move"] != control["move"]:
                    moves.add(case)
        result[name] = {
            "reference": ref,
            "rounds": len(work[name]),
            "ms_per_round": round(1000 * median(elapsed[name].values()), 3),
            "nodes_per_round": int(median(nodes[name].values())),
            "paired_time_vs_reference_pct": paired(elapsed[name], elapsed[ref]),
            "paired_time_vs_base_pct": paired(elapsed[name], elapsed["base"]),
            "nodes_vs_reference_pct": paired(nodes[name], nodes[ref])["median"],
            "positions_with_score_change": sorted(scores),
            "positions_with_move_change": sorted(moves),
            "initialization_seconds": round(header["initialization_seconds"], 3),
            "counters": {label: sum(row["tt_counts"][i] for row in counter_rows)
                         for i, label in enumerate(COUNTERS)},
        }
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("raw", type=Path)
    args = parser.parse_args()
    print(json.dumps(summary(args.raw), indent=2, sort_keys=True))

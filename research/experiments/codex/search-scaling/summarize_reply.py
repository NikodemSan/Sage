"""Verify the archived search iterations and count actual intervention sites."""

from collections import Counter
import json
from pathlib import Path
import sys

from probe import choices, read
from trace_reply import EVENTS


def summarize(raw, traces):
    original = choices(raw)["net4"]
    forced = {row["case"]: row for file in raw.glob("forced-net4-*.json") for row in read(file)["results"]}
    cases = read(raw / "cases.json")
    summary = []
    for path in sorted(traces.glob("*.json")):
        if not path.name.startswith(("reply-", "probe-", "knight-")):
            continue
        trace = read(path)
        index = trace["index"]
        assert trace["game"] == cases[index]["game"]
        line = trace["oracle_line"]
        assert line[0] == forced[index]["reference"]
        for mode, variant in trace["variants"].items():
            iterations = variant["iterations"]
            expected = original[index]["iterations"]
            if mode == "isolated":
                assert iterations == forced[index]["forced"][line[0]]
            elif mode == "ordinary":
                assert iterations == expected
            else:
                assert iterations[:-1] == expected[:-1]
                assert iterations[-1]["move"] == expected[-1]["move"]
            by_node = {}
            for event in variant["events"]:
                kind = event["event"]
                assert set(event) == {"event", *EVENTS[kind]}
                node = event["node"]
                if kind == "N":
                    assert node not in by_node
                    by_node[node] = event["ply"]
                else:
                    assert node in by_node
            root_steps = [row for row in variant["events"]
                          if row["event"] == "M" and row["ply"] == 0 and row["move"] == line[0]]
            assert root_steps
            ic = Counter(row["event"] for row in variant["events"] if row["event"] in ("B", "D", "O"))
            summary.append(dict(file=path.name, game=trace["game"], mode=mode,
                                final=iterations[-1], root_steps=root_steps, interventions=dict(ic)))
    assert len(summary) == 28
    return summary


if __name__ == "__main__":
    print(json.dumps(summarize(Path(sys.argv[1]), Path(sys.argv[2])), indent=2, sort_keys=True))

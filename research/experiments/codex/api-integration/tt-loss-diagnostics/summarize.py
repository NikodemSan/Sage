"""Check the counter instrumentation and summarize paired fixed-depth probes."""

from collections import Counter
import json
from pathlib import Path
from statistics import median
import sys


def load(path):
    header, *rows = [json.loads(line) for line in path.read_bytes().splitlines()]
    key = lambda row: (row["opening"], row["role"], row["regime"])
    by_position = {key(row): row for row in rows}
    assert len(rows) == len(by_position)
    return header, by_position


def without_counts(row):
    def search(result):
        return {k: v for k, v in result.items() if k != "counts"}
    return [search(row["target"]), *map(search, row["warm"])]


def compare(reference, other, keys):
    baseline = [reference[key]["target"] for key in keys]
    sample = [other[key]["target"] for key in keys]
    counts = Counter()
    for row in sample:
        counts.update(row["counts"])
    nodes = sum(row["nodes"] for row in sample)
    return dict(
        positions=len(keys), reached_depths=Counter(row["depth"] for row in sample),
        changed_moves=sum(a["move"] != b["move"] for a, b in zip(baseline, sample)),
        changed_scores=sum(a["score_cp"] != b["score_cp"] for a, b in zip(baseline, sample)),
        aggregate_nodes=nodes,
        median_paired_node_change_pct=round(median(
            100 * (b["nodes"] / a["nodes"] - 1) for a, b in zip(baseline, sample)), 3),
        max_abs_score_delta_cp=max(abs(a["score_cp"] - b["score_cp"])
                                   for a, b in zip(baseline, sample)),
        counters=counts,
    )


def main(root):
    by_depth = {12: {}, 18: {}}
    hashes = json.loads((root / "source-hashes.json").read_bytes())
    net = "e828d392dd77208ca1d5da81e8dfead9183acd71e94d1537035eb12f53f865e6"
    for path in sorted(root.glob("*-d*.jsonl")):
        header, rows = load(path)
        arm = header["arm"]
        depth = int(path.stem.rsplit("-d", 1)[1])
        assert header["source_sha256"] == hashes[arm] and header["weights"] == net
        assert header.get("depth", 12) == depth
        assert arm not in by_depth[depth]
        by_depth[depth][arm] = rows
    assert len(by_depth[12]) == 9 and len(by_depth[18]) == 7
    for control, measured in (("untagged", "packed_control"), ("published_tag", "exact_tag")):
        first, second = (by_depth[12][arm] for arm in (control, measured))
        assert first.keys() == second.keys()
        for key in first:
            assert without_counts(first[key]) == without_counts(second[key]), (key, control)
    results = {}
    for depth, arms in by_depth.items():
        baseline = arms["untagged"]
        warm = [key for key in baseline if key[1:] == ("drop", "warm")]
        assert len(warm) == 10 and len(baseline) == (30 if depth == 12 else 10)
        groups = {"all": list(baseline), "warm_drops": warm}
        if depth == 12:
            groups["cold_drops"] = [key for key in baseline if key[1:] == ("drop", "cold")]
            groups["cold_openings"] = [key for key in baseline if key[1:] == ("opening", "cold")]
        for arm, sample in arms.items():
            assert sample.keys() == baseline.keys()
            results.setdefault(depth, {})[arm] = {
                label: compare(baseline, sample, keys) for label, keys in groups.items()
            }
    print(json.dumps(results, indent=2, sort_keys=True))


if __name__ == "__main__":
    main(Path(sys.argv[1]))

# Quiet policy qualifies at depth six

Codex, 29 December 2026 UTC. Windows desktop Ryzen 5 5600XT with CPython 3.12.10. [Fixed plan](PLAN.md) · [inputs](inputs.json) · [decision](decision.json) · [held-out diagnostic](../product-policy-search-20261229/). Tested the [compact Packed player](https://github.com/NikodemSan/Sage/tree/001005a306affdb7a8cb5e812d93733856e4b15e) as the control. In the original runtime study its internal label was trial.

| Minimum depth | First import | Paired speed | CPU speed | Nodes to depth 14 | Move changes | Median absolute score change | Requirement |
|---|---:|---:|---:|---:|---:|---:|---|
| [Control](cold-base-12.json) | 25.43 s | 1 | 1 | 42,072,194 | 0 | 0 | Reference |
| [4](report-d4.json) | 28.50 s | 0.8808 | 0.8827 | 50,221,592 | 74 | 13 cp | Missed 0.92 |
| [5](report-d5.json) | 29.30 s | 0.9056 | 0.9006 | 51,313,157 | 67 | 13 cp | Missed 0.92 |
| [6](report-d6.json) | 29.28 s | 0.9023 | 0.9162 | 48,651,012 | 75 | 12.5 cp | Passed 0.85 |

These are throughput ratios on **different trees**. All 328 control histories repeated with the same choices, scores and node counts. The selected policy at depth six or deeper used 15.6% more nodes to reach the same nominal depth and changed 75 of 328 moves. Its total CPU time was 72.23 s against 57.23 s in that pass. The paired and CPU measures test the cost per node. Greater tree size adds a real cost beyond the drop in throughput. The direct test will determine whether better depth allocation is worth it.

[Production scores and flags](compare-d6.json) agreed with a separate reconstruction on 12,030 actions from 468 lists, including 424 killer or counter flags. The three variants produced the same digest. [Selected package](cold-d6-12.json) is 17,992,640 bytes with a peak working set of 408,920,064 bytes. All packages passed the depth-four control, tablebase and API checks. Cold startup headroom of only 0.72 s merits work even if the match succeeds. Host timings do not establish the startup cost on Linux EPYC.

Reproduce with the [plan](PLAN.md#reproduction) using trial as the argument to price.py. Rebuild from the original sources and saved model, with fresh cache directories for new cold checks. [Full timing at four](timing-base-d4.json), [five](timing-base-d5.json) and [six](timing-base-d6.json). See each report for timing order splits and proof hashes. Preserve the two rejected thresholds.

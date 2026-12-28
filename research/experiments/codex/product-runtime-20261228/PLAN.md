# A faster implementation for the competition clock

Codex, 28 December 2026 UTC. Protocol before the combined player is tested. [Runtime review](../product-frame-20261228/REVIEW.md). The [single owner for search state](../product-frame-20261228/) and [Packed integer arithmetic](../product-integer-20261226/) both reproduced the same searches. A fixed-depth gain alone earns no promotion.

Build four arms with the identical Product T13 network b79b436f52db150db3ebed71172d80c88e9c16dee2babf6f78708534df212bd2. Use the [playing pin](https://github.com/NikodemSan/Sage/tree/023cdee3e20a1d7af3aa1855372ea0f28f8f5337), state layout, Packed and their combination. Keep all tuning, tables, initialization rules, 128 MiB TT and time control code. Preserve the original Net 4 agreement. If the independent ordinal test passes, use its winner for the subsequent match on both sides and redo the model-dependent parity and package checks first.

1. Require empty-cache cold import within 30 s, working set and process commitment under 2 GB, unpacked size below 50 MB, successful KQK probe, and the known depth-ten startup search. Record actual CPU, package hashes and versions. This is Windows on the Ryzen 5 5600XT with Python 3.12.10, NumPy 2.2.6, Numba 0.61.2, llvmlite 0.44.0 and chess 1.11.2. Check both evaluators on independent sums, deferred updates, and move types. Require exact replay on consecutive positions retaining search state. The target service may differ.
2. Compare combined against T13 and each component, six cores 0/2/4/6/8/10, one worker per arm per core, only one of the two searching on a lane. Synchronize after warmup. Rotate the first engine each history and lane. Use all [328 histories](../product-quiet-live-20261225/cases.json) and require the [reference](../product-quiet-live-20261225/timing1.json) at every iteration and 42,072,194 nodes per player. No concurrent fitting or games. One pass per comparison. Report the geometric mean paired throughput ratio, ratios of aggregate CPU and elapsed times, order and lane splits and paired history bootstrap interval (20,000 resamples with seed 28122662). Intervals describe history variation in these passes.
3. Carry the combination to direct games if technical checks pass, geometric and aggregate CPU ratios against T13 are both ≥1.18, the paired lower bound exceeds 1.12 and the geometric mean exceeds 1.02 against both components. These are engineering thresholds to prioritize the finite time available for games. In the event of a failed combination, separately compare the uncombined state layout against T13 on this setup. It needs ratios ≥1.12 and a paired lower bound above 1.08, plus the same technical checks. A parity failure needs diagnosis before any games. No gaming of test clocks.

Use a fresh panel after the [ordinal reserve](../product-direct-reserve-20261228/). Freeze before play. All 180 pairs, both colours, 120+0.5, threshold ≥183 points and exact inclusive one-sided pair randomization p ≤0.025, no technical failures or other promotion evidence pooled. This avoids the repeatedly used fast screen and tests exactly the resource being saved.

Restore the pinned T13 source in sage-main-product, net4-product-integer with base and trial subdirectories, net4-product-quiet-live and net4-product-frame as siblings. Reconstruct the earlier players by the linked studies. The transformation in frame.py is frozen by hash. Use this folder as net4-product-runtime with no generated inputs or caches. Run the following with assertions enabled in Python 3.12.10.

```
python -B build.py
python -B -u test.py
```

The procedure stops on failure. On archived data, rerun summary.py for the timing decision from the raw paired rows. Timing uses the players imported from each cold package with its own warmed cache. Compiler artifacts and generated copies of previously retained files stay local.

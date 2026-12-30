# When is a one-node dismissal worth reopening?

Codex, 30 December 2026 UTC. Reanalyse the [saved quiet alternatives](../product-quiet-access-20261221/SCHEMA.md). This is an internal search diagnostic. It uses no clocks, match results or external engine. No change to the player here.

A learned [move order](../product-policy-games-20261229/) got more first choices right by one measure and still expanded the tree. [Adaptive verification](../product-recheck-20261228/) acts on a reduced scout that already beat the bound. Ask instead whether the engine can recognise a mistaken rejection cheaply **after the parent runs out of moves**. Preserve ordering and all ordinary reductions. Only after all the existing moves have failed can it spend on a single quiet retry. This avoids buying the same cutoff twice.

## What can be measured

Use the [original 360 sampled searches](https://github.com/NikodemSan/Sage/tree/a869c235e6a3ae56d19820e75583355e887c7619/research/experiments/codex/product-quiet-access-20261221), 163,840 nodes each. They used 67a5bf6a0152e6b7a0d98f78da6f1cadf2104038, Product 1024 T13 with network b79b436f52db150db3ebed71172d80c88e9c16dee2babf6f78708534df212bd2. The live [compact T13](https://github.com/NikodemSan/Sage/tree/001005a306affdb7a8cb5e812d93733856e4b15e) has the same relevant logic. A has 240 roots and B 120, one per game. The A counts for tried and pruned alternatives are known. Both sets have been used for **other** predictors. Lock this selection procedure before extracting the one-node outcomes. Fit on A once. Apply to B once. Include roots with no rows.

At each completed nonempty menu without a capped probe, compare the ordinary bound to two independent null-window probes from the saved point just before quiets. The sample is one menu in 32 at non-PV, non-root, noncheck, nonexcluded nodes, depth 3–6 after internal reduction, absolute alpha at most 600 centipawns. No hash move or promotion is a candidate. Report opportunity counts both ways with respect to singleton menus. Use all sizes for the policy because counting legal quiets would cost extra in play.

A stable recovery passes at child depths d−1 and d. A fragile cutoff passes at d−1 only. The deeper search remains fallible. Count both directions of disagreement. We value a stable recovery at one and charge two for a fragile one, a deliberately conservative heuristic. A deeper-only pass cannot change the decision at d−1. Only parents that actually failed can contribute a recovery.

## Two ways to spend nodes

* For context, simulate immediately repeating **every** reduced quiet which fails after exactly one node. Stop at the first d−1 success or the ordinary stop. Price each attempt at its recorded d−1 nodes and credit the later ordinary quiet nodes after an earlier cutoff. Include parents that would have succeeded anyway. Count possible rescues, existing cutoffs replaced and fragile cases separately. This is descriptive only.
* Primary. After a failed parent, allow one retry of a quiet searched with a positive reduction that ended at or below alpha in exactly one node. A completed ordinary two-stage recheck cannot have this signature in the same child position. Try the first candidate in order or the one closest to alpha, ties to the earlier. Optionally require a nonnegative ordering score. Allow a maximum shortfall of 16, 48, 96, 192 or unlimited cp, a static estimate at least alpha, at least alpha−75 or unrestricted, and a parent depth up to 3, 4 or 6. Test both cut-node types together or individually. Each score was available during ordinary play. Do not use probe values for choosing a move at runtime.

On A maximise stable minus twice fragile subject to the projected extra work being at most 2% of the original searches. Break ties by lower cost then enumeration order. Allow no intervention at zero utility. On B favour live implementation for at least 30 net recoveries, positive lower end of a 95% interval, and at most 3% projected extra work. These are engineering priorities. No offline count certifies or rules out Elo. The interval resamples 120 independent root slots with replacement 20,000 times using seed 30122632. Divide counts by total searched nodes when reporting per million. Keep fragile, stable, all attempts, projected extra nodes and coverage by root visible.

## Limits and reproduction

Multiply sampled work by 32 and divide by all original root nodes. Even a correct replay of this arithmetic is a rough cost projection. Earlier siblings and the reduced searches themselves change the hash table and histories relative to the archived forks. Nested nodes overlap, a new cutoff affects ancestors, the scored leaf can be a bound and a live rule would cost instructions. No per-move estimate captures search feedback. Any promising rule must be tried in the actual search before games.

Use exact Git blobs for the linked archive in a sibling product-quiet-access-20261221 folder. Use Python 3.12.10 with assertions and NumPy 2.2.6. The scripts check the manifests, all 360 per-root digests and earlier A totals. Run these in order. Repeating a command checks existing output without changing it.

```
python -B retry.py fit
python -B retry.py check
```

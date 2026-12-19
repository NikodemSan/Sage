# Do better static scores improve decisions inside Sage?

Codex, 17 Dec 2026 UTC. Private exploratory evidence. Keep conventional 512. No Elo estimate.

## Method

PLAN.md preceded scoring. Used the 48 distinct TWIC game roots of net4-width512-regions11 with history, 24 deliberately early. Ryzen 5 5600XT, Windows, 128 MiB TT, source 5df4e2f5bfe9abeb8fe37f190eafb56ff0614f38 and eight-region 512. See meta.json for hashes, adapters, libraries and data locations and sha256.json for final evidence. The sole search edits were isolated trace or ablation copies. All 48 traces reproduced the archived depth-15 choices, scores, iteration records excluding ms and 10,351,320 total nodes. Extracted 636,140 eligible visits and 100,094 parent calls with at least two eligible children. Sampled 16 pairs per root without reusing a parent or child board key across pairs. Reconstructed legal paths and verified 1,536/1,536 recorded raw evaluations against fresh 512. Median ply 11. 586/768 parent positions had at least 21 pieces.

Graded 48 roots and 1,536 children at both budgets. Fresh Stockfish 18, 32 MiB, one thread each on CPUs 0,2,4,6,8,10. Child scores from child perspective. Regret averages absolute SF gap on reversed order, half on network tie and zero otherwise over all eligible pairs. 95% descriptive intervals from 20,000 paired bootstrap draws of whole roots, seed 171226. No multiple-testing adjustment. Same pairs, two budgets, no independent replication.

| Evaluator | 30k regret, 588 pairs | 120k regret, 577 pairs | 120k absolute error | 120k regret minus 512, 95% interval |
|---|---:|---:|---:|---:|
| Net 4 |14.72|15.34|58.85|+0.61 [-2.25,3.53]|
| Epoch four |16.72|17.52|55.40|+2.80 [0.97,4.68]|
| 812M 256 |15.79|16.57|53.18|+1.84 [-0.07,3.80]|
| Conventional 512 |14.01|14.73|51.43|reference|
| Joint 512 |13.73|14.20|51.30|-0.52 [-3.05,1.83]|
| Eleven regions |14.58|15.01|52.12|+0.28 [-2.69,3.34]|
| Actual corrected 512 |14.06|14.78|51.84|+0.05 [-1.52,1.44]|

Only the 512 generated this tree. The 48 game-root control favored Joint (absolute errors 43.39 vs 48.77 cp on 44 in-band roots at 120k). Its advantage shrank on the frontier. Composition differs. On 576 jointly in-band pairs the two SF budgets strictly reversed order 64 times. For 198 with both labels agreeing by at least 40 cp, 512 reversed 49 and all three 512 designs reversed 29 together. See metrics.json for clipping sensitivity and examples.json for large stable misses.

## Why ranking alone is a poor target

Post-hoc window check in windows.json. At 120k the 512 strictly reversed 185 pairs. In 166 both actual corrected scores cleared the same child beta. Both moves therefore failed to improve the parent alpha at that point. In 122 of those 166 BOTH SF budgets also put BOTH children above or at the threshold. In seven at least one child was 50 cp or more below that cutoff at both budgets. Returning bounds may still influence later search. SF and Sage scales and histories differ. Sampling two visited quiet siblings favors rejected moves. These frequencies cannot estimate the rate across all nodes. Do not use the raw number of inversions to justify a ranking-loss training pipeline.

## Exploratory isolation and transfer

Fresh FEN-only 512 searches, new state per child. At 120k, regret at depths 1 through 4 was 11.08, 13.50, 13.41, 14.32 cp. Large positive bias at d2-4 led to two scratch controls. Disable only late-move pruning at remaining depth one on wide-window nodes (pv), or on all nodes (nolmp). Other filters remain. At d4 the 120k regret dropped from 14.32 to 9.58 (paired change -4.74 [-7.40,-2.43]) or 8.30. Nodes rose 37% or 70%. At 30k pv change -3.94 [-6.49,-1.60]. In 1,154 in-band children pv reduced overestimates of at least 200 cp from 190 to nine. Initial expectation of identical first iterations was wrong because checking moves can extend back to depth one. The guard failed and was replaced with a check that all changed first iterations had legal checks available. 150 pv traces changed at d1 including 51 scores. No exclusions. See probe.jsonl, followup.json, pv.jsonl, nolmp.jsonl and ablation.json.

Restored normal history from the 48 games and tested pv only, no games played. Absolute score error vs 120k at depth four fell from 77.36 to 26.30 cp but at depth 15 was 16.41 vs 17.09. Total nodes fell 3.68% [-15.12,+8.23] at depth 15, no speed inference. Ten final moves changed. Graded both moves on each changed root with fresh SF child searches. Including 38 ties, pv minus original averaged -0.35 cp [-4.31,+2.85] at 120k and -1.96 [-6.00,+1.46] at 500k. See full.jsonl, full.json and grade.json. The sample was reused and too small to adjudicate small effects. Park both overrides.

## Decision and reproduction

Next prioritize a fresh test of root relevance before paying for labels. On disjoint games sample actual cutoff decisions including single-child nodes, measure stable SF threshold disagreements and replay with narrowly corrected decisions versus matched controls. Check resulting root moves independently at equal resources. Only consider training for these cases if the gain survives full search.

Run from a fresh sibling folder with the local inputs in meta.json. System Python with -B, in order, trace.py, labels.py, nets.py, analyse.py, probe.py, followup.py, ablation.py pv, ablation.py nolmp, compare.py, full.py, grade.py, windows.py and summary.py. Preserve directories. Raw evidence and copied source local only. No shared baseline change, publication or training.

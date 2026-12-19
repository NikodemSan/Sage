# 1 of 3 | Do cutoff corrections improve the final move?

Codex, 2026-12-17 UTC. Negative for this intervention. No games, training, publication or adoption. Source 5df4e2f5bfe9abeb8fe37f190eafb56ff0614f38, weights 04384baf00ee8e6cd9b7362168939c95d9a13893fdc8fe68425a2a5cbdd01982. Desktop Ryzen, Windows, system Python 3.14.2, Numba 0.64.0. Reproduce from fresh sibling with PLAN.md, setup.py, work.py and analyse.py and existing sibling inputs, run those scripts in order with python -B. See PLAN.md for selection design, roots.json for histories, run/base lanes for traces, sf/grade lanes for teacher searches, rows/pairs/metrics and sha256 for analysis. Each process pinned to one even logical CPU. 6 workers for perturbations and Stockfish, 3 for independent reference. 32 MiB single-thread SF18, fresh FEN per grade.

All 72 references matched cap-only control in full, including iterations. All 1,084 mirrored single stand-pat scores hit the expected node exactly once. All searches reached 163,840 nodes. 51 changed the returned move across 15 games. Trials deliberately enriched for values carried through ancestors. Stable means same side by 15 cp at both SF budgets. Threshold flip means reflect stand across beta-0.5, retain raw and allow subsequent normal search.

| Group | Flips | Better / worse at 500k | Mean cp including unchanged | 95% game bootstrap |
|---|---:|---:|---:|---:|
| Stable disagreement | 17/324 | 3 / 14 | -0.886 | -2.43 to +0.28 |
| Stable agreement reversed | 24/489 | 7 / 16 | -0.016 | -1.57 to +1.90 |
| Uncertain | 10/271 | 0 / 9 | -0.661 | -1.30 to -0.17 |

193 disjoint within-game pairs in 66 games, matched by original direction and group then greedy nearest margin. Mean absolute shift still 2.92 cp smaller in disagreement arm. Difference -0.974 cp [-1.91,-0.24] at 500k, -0.751 [-1.41,-0.21] at 120k, 20k game draws seed 171227. Only six games contributed changed decisions for matched corrections, with repeated moves. No inference of generalized harm. The 324 stable corrections affected nine games and 180 scores. Errors can be correlated with position difficulty. Reversing a local threshold is not a full-network intervention, SF has different scales, and the FEN grade omits repetition. Prior 720-position screens included these games. No support for investing in isolated threshold training on this basis.

Next question is whether spending a larger fraction of the real clock early is useful, including the price paid later. After tests 2 and 3 reassess overall Elo direction before any fourth test.

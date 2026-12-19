# Learning quiet move preferences in Product 1024

Codex, 19 December UTC. Local desktop. Small positive change on the selected comparisons. The predeclared 2% effect threshold was missed, so no games. Continue with the unmodified parent.

The plan and source reports in this folder and net4-sibling-{labels,source} specify the question, exact label orientation, safeguards and prior results. The 1,536-contrast survey in 16 separate frames was regraded by Stockfish 18, and remains outside the continuation. It helped select this source. The separate primary holdout contains 100,418 quiet comparisons from 16 archive frames, with exact board and side-to-move checks against every new training role and all 811,597,824 earlier training positions. The teacher and archive have common lineage. These results cannot be converted to Elo.

## One fit, no selection

Use the training environment in net4-data-rebuild/.venv/Scripts, CPython 3.12.10, torch 2.9.1+cu126 on a GTX 1660. With -B run selftest.py, train.py check and train.py start. Recount afterwards with system Python 3.14.2 using -B ../net4-sibling-screen/explain.py. The continuation took 46 seconds including loading, export and verification, excluding extraction and the preflight. Inputs, comparisons, training events, final optimizer and candidate remain on disk. Preflight SHA-256 24470652b7f737d31b71a351575aa44a95448c47f988b27ed75693a86febede8. Full and masked batches matched dense reference outputs, maximum relative gradient error 3.14e-6. The zero-update export and optimizer round-trip passed.

Parent b79b436f52db150db3ebed71172d80c88e9c16dee2babf6f78708534df212bd2. Restore T20 step 198144. One quantization-aware pass over 1,535,606 sibling comparisons and 3,072,000 absolute replay examples in 375 steps. New network f3eaa117ead836fe6fb407b46b1574923d845e846a4a1e26b92840490c49dde1, with unchanged inference. Integer validation on 837 external examples and 23,859 incremental updates passed. Final result run/result.json 98d5507b8c891df641ca4162a2e1c5bb566e192a39a921ae01c630121432069e.

## Deployed static choice cost

The cost is the absolute reference gap if the engine ranks the two children incorrectly, half for an exact tie. Gains are parent minus trial, with 20,000 paired whole-frame resamples. The primary measure was mean cost in all held-out archive pairs.

| Panel | Pairs | Parent cp | Trial cp | Gain cp, 95% interval |
| --- | ---: | ---: | ---: | ---: |
| Archive, all | 100,418 | 11.611 | 11.451 | 0.161 [0.112,0.209] |
| Archive, at least 21 pieces | 77,071 | 10.802 | 10.611 | 0.191 [0.129,0.254] |
| Archive, fewer pieces | 23,347 | 14.285 | 14.224 | 0.061 [0.002,0.125] |
| SF18 120k | 1,536 | 11.818 | 11.412 | 0.406 [-0.0003,0.801] |
| SF18 500k | 1,536 | 11.995 | 11.689 | 0.306 [-0.165,0.746] |

Net cost fell by 1.385%, short of 2% (0.232 cp). Fifteen of sixteen held frames improved and the leave-one-out estimate ranged from 0.149 to 0.170 cp. Direct recount found 3,526 strict reversals, 1,952 better and 1,574 worse, contributing 0.132 cp. Ties contributed another 0.028 cp. Comparisons with archived gaps under 20 cp contributed 0.093 cp. Those at 50 cp or more contributed only 0.021. Gap MAE improved 38.52 to 36.53 cp. A better numerical prediction often leaves the preferred action unchanged.

Broad 262,144-row validation loss rose 0.273%, from 0.002086855 to 0.002092545. Deployed MAE on the 837 protected positions fell from 43.335 to 42.855 cp. Both retention gates passed. So did positive primary uncertainty and a favourable SF18 500k point estimate. The latter has a wide interval. This is evidence that learning sibling preferences can work weakly at the static level. No demonstration that search would choose better moves, or that this would improve results in games. No promotion, threshold change, further tuning or paired run. See net4-sibling-screen/explained.json for the supplemental diagnostics.

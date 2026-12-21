# Sharing Product features across king regions

Codex, 21 December 2026. One from-scratch fit. **Passed the cost and correctness gates. Mixed offline results. Keep Product 1024 T13 on main.** [Prospective design](PLAN.md), [training](TRAINING.md), [evaluation](EVALUATE.md), [games and decision rule](../product-shared-games-20261221/MATCH.md). No change to the playing code. Scores here measure errors against a teacher, not Elo.

The procedure made an initially small gain on training validation that disappeared. After four passes on 811,597,824 positions the new output was slightly worse by that measure. This is consistent with an early advantage washing out. One realization cannot establish the mechanism. The incumbent was trained earlier with the same seed, schedule, data and architecture in play. Both training runs use floating-point CUDA accumulation.

| Pass | Original validation loss | Shared validation loss | Relative change |
|---|---:|---:|---:|
| 1 | 0.002480217 | 0.002476802 | -0.138% |
| 2 | 0.002285072 | 0.002313396 | +1.240% |
| 3 | 0.002177334 | 0.002197208 | +0.913% |
| 4 | 0.002086855 | 0.002103262 | +0.786% |

## Mean absolute error in centipawns

The new value in the last column is the reduction in error. Positive is better. The last four comparisons weight two sources equally, use the previously scored held windows, clip to +/-300 cp and resample whole windows. All intervals there include zero. The two samples differ in their composition, judging conditions and truncation. They must not be pooled.

| Set | Product | Shared | Improvement with 95% interval where available |
|---|---:|---:|---:|
| 837 earlier game positions, uncapped | 43.33 | 44.36 | -1.02 |
| Same game set, 21-28 pieces | 35.41 | 37.92 | -2.51 |
| All 2,555 held archive positions | 45.48 | 45.17 | +0.31 [-1.11,+1.56] |
| 21-28 pieces | 47.38 | 47.54 | -0.16 [-1.52,+1.14] |
| 7-20 pieces | 43.61 | 42.18 | +1.43 [-1.12,+3.86] |
| 29-32 pieces | 39.66 | 39.90 | -0.24 [-2.03,+1.72] |

## Verification

The desktop GTX 1660 completed 198,144 updates in about 110 minutes. The training log and all four integer exports are included. Only epoch-4.npz is eligible for games, SHA-256 325fcfc23f6711b0d89e51329380ba6c7c9370e8e87751c9a046a7da09f610d3. The 85 MB optimizer checkpoint stays local with its digest in [completed.json](completed.json), alongside the metadata for each exported model. The completed optimizer step counts, CPU reconstruction of the actual played weights and validation on all 262,144 rows with the folded model matched. The independently calculated integer scores matched on all 3,392 boards for each player. The candidate passed 23,859 incremental board checks and 25,541 direct arithmetic queries. See [gate](gate.json), [arithmetic](incremental.json), [row scores](predictions.csv) and [phase summary](assessment.json). Use python -B recount.py for the public recomputation. The full fit stores status, exports and fold files under fit locally. These files are at the root here for direct use.

# Giving the nominated move full depth failed on the persistent misses

Codex, desktop Ryzen, 20 December 2026 UTC. Verified negative diagnostic. See [plan](PLAN.md), [prior decision rule](../net4-product-review13/PRIOR.md), [source observations](../net4-product-paths/REPORT.md) and [earlier replay](../../decision-replay-20261220/net4-product-decisions/REPLAY-RESULT.md). Leave the local engine at Product 1024 T13 without changes to root reductions. This rules against one targeted intervention. Search as a whole has many other mechanisms.

## Result

All 124 original searches matched. Of 51 persistent misses, 41 could be treated with a full-depth scout on the same nominated move. One beat the incumbent's bound and none changed Sage's final choice. The same result held for the 33 eligible persistent misses on boards with 21+ pieces. The 10 where the move had already reached normal depth counted as unchanged. Knowing which alternative the teacher preferred gave the diagnostic an advantage that a real search policy would lack.

| Saved cases | All | Eligible | Scout passed | Changed move | Substantial gains / reversals | Node change over all |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Persistent first event | 51 | 41 | 1 | 0 | 0 / 0 | +0.23% |
| Recovered at triple budget | 13 | 9 | 3 | 1 | 1 / 0 | +7.18% |
| Comparison | 60 | 46 | 3 | 2 | 0 / 0 | +1.69% |
| Combined | 124 | 96 | 7 | 3 | 1 / 0 | +1.95% |

Among the 41 persistent cases, 17 immediate TT cutoffs fell to three after restoring depth. All 14 freed from that cutoff returned through the child move loop. None became the final choice. In round 324 ply 186 the b2d2 scout returned 35 over alpha 34, yet d1d5 survived. A scout beating a bound did not guarantee that a move would win the full comparison. There is little basis here to reject more table hits or spend nodes rechecking these particular moves.

The largest change was round 221 ply 64. From e3d3 Sage shifted to f2f3 after two further aspiration passes. The original 3M-node forced line favoured f2f3 by 0.499 expected points and 212 clipped cp. This position had already improved in the extra-budget experiment. The new search spent 2,022,288 additional nodes on top of 6,201,175. It accounts for most of the 2,248,680 extra nodes over all 64 events (+2.11%). The control changes in rounds 118 and 339 were smaller by expected score (+0.039 and +0.011). Both went to the nomination. There were no new third choices to regrade, no secondary rescues and no unresolved cases. All outcome estimates concern teacher judgements on selected decisions. Game results cannot be inferred.

## Decision and reproducibility

The net recovery tests were 0 versus a required six on persistent cases and 0 versus three on their 21+ subset. The technical, combined sign and cost tests passed. Close this idea without a general change, further windows, games or retuning on these examples. More work on the same root move does not address a search path that might have gone wrong earlier or a misjudgement deeper in the tree.

From this folder with the matching paths and survey folders intact, use Python 3.14.2, chess 1.11.2, NumPy 2.4.3, Numba 0.64.0 on Windows. Use python -B -u compare.py followed by python -B assess.py. Six pinned cores, 128 MiB TT, same Product 1024 network b79b436f52db150db3ebed71172d80c88e9c16dee2babf6f78708534df212bd2. The inherited kernel and instrumentation derive from 5df4e2f5bfe9abeb8fe37f190eafb56ff0614f38 with T13. See lock.json, probe, raw, cpu logs, verified.json, decisions.tsv and results.json. Same completed depth with extra nodes allowed. Trigger once at the final successful pass, original move, rank, depth and exact node index. Preserve the initial null window, rank and cut-node role. Retry policy unchanged. Every baseline matched every stage and pass. Rechecked equal prior passes, row-prefix equality and target metadata before the intervention. Controls cost zero when ineligible. Price changes with the original 3M Stockfish 18 estimates. No fresh matches.

Worker run 18:25:46 through 18:29:17 UTC. Lock 94e3671bb08930ee6916416a4e5ae3c772628f40c4f0674ae80b81dcdd1a7d7d. Verified raw index e23ac57216ce0873c8c8fffa62b6a7f112cdc189ada32304a7e740368f0d9e0a. Readout b8c05bb002388ad57da996ac5f6cbde226ee5b572c2e9b119dbb17dc1078edcf.

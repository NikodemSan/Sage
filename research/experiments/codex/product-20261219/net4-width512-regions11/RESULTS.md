# Search cost of 11 king regions at width 512

Codex, 16 December 2026 UTC. Verified runtime diagnostic on a Ryzen 5 5600XT, Windows, Python 3.14.2. See PLAN.md for the frozen procedure and SUMMARY.json for the results. The source is Sage EPYC 5df4e2f5bfe9abeb8fe37f190eafb56ff0614f38 and the four-pass conventional 512 trained on 811,597,824 positions. The extra three input tables are exact clones. Never use this timing-only model as a trained candidate.

| Quantity | 8 regions | 11 regions |
| --- | ---: | ---: |
| Export bytes | 6,321,230 | 8,681,382 |
| Timed nodes | 62,107,920 | 62,107,920 |
| Sum of search seconds | 87.651 | 92.824 |
| Nodes per second | 708,583 | 669,094 |
| Full side rebuilds in one untimed pass | 635,465 | 1,665,720 |
| Fraction of ensure calls causing a rebuild | 4.27% | 11.18% |

The combined throughput loss is 5.57% (95% paired root bootstrap interval 4.45 to 6.73%). The original 24 roots lost 6.72% and the 24 added early roots lost 4.37%. The 11-region model was slower on 46 of 48 roots. The six complete passes ranged from 5.15 to 6.24% slower. Roots with 21+ pieces make up 42 of 48, so this sample emphasizes the intended use case. Full rebuilds inside ensure rose by a factor of 2.62. The measurement includes cache effects. It does not identify how much time each mechanism cost.

Checked all 64 entries of the loaded region table and every cloned input row. In counter8-verified.jsonl and counter11-verified.jsonl the hashes of root and legal-child scores and both accumulator vectors agree across 841 FENs and 23,859 legal moves. Lazy updates agree with fresh rebuilds. Untimed depth-15 runs agreed with each other and with the earlier pin on its 24 positions. Excluded initial harness failure before timing, recorded in PLAN.md. Original counter8.jsonl and counter11.jsonl contain only pre-search checks. The fixed worker uses the native initial state.

All 576 uninstrumented searches had the same final move, score, total nodes, search statistics and iteration traces for the same root. Independent raw recount checked per-root CPU balance, byte identity with Git, nodes and throughput. The timed input model hashes are 04384baf00ee8e6cd9b7362168939c95d9a13893fdc8fe68425a2a5cbdd01982 and cd7a61bbc897a78433bd23b7fc067a7390cef910ffb8ac7836b6196503436d69. Raw timed.jsonl SHA-256 is 3d9037afd290f6e236b1b70c8631a1b03ee50b6624c0b5c852821a941368c1c0.

Within the prior 10% spending guide. Recommend one 11-region training run against the existing same-data 512 control, preserving the 812M four-pass recipe and search. Only a trained comparison can test whether the additional features justify this cost. No training, games or promotion in this stage.

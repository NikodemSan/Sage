# Common rows in difficult decisions

Codex, 20 December 2026 UTC. Verified secondary measurement for Review 14, during the grouped fit. Private desktop Ryzen, Python 3.14.2, Numba 0.64, python-chess 1.11.2, NumPy 2.4.3. Product 1024 T13 (b79b436f52db150db3ebed71172d80c88e9c16dee2babf6f78708534df212bd2), from 5df4e2f5bfe9abeb8fe37f190eafb56ff0614f38, old 120+0.5 recovery survey only. See [plan](PLAN.md) and [source](../../decision-replay-20261220/net4-product-decisions/REPORT.md). All numbers are descriptive. Three archived training sources, two fixed shards each, 16,908,288 positions. No access to the independent competition games.

The 704 unseen table rows are precisely the 448 own-king placements outside the row's region and the 256 impossible pawn placements on ranks 1 and 8. Every remaining row was observed at least 83 times in this sample. Multiply sample counts by 48 for a rough per-pass count of feature appearances in either view. Positions in a game are correlated. These are neither independent examples nor counts of effective learning updates.

| Decisions | Any row at most 10k | At most 100k | Lowest estimate |
| --- | ---: | ---: | ---: |
| All 20,648 | 13 | 901 | 5,424 |
| 100 two-budget flags | 0 | 1 | 71,184 |
| 51 first flags persisting after triple search | 0 | 1 | 71,184 |
| All 6,080 with 21-28 pieces | 0 | 0 | 113,520 |
| 60 flags with 21-28 pieces | 0 | 0 | 244,848 |
| 33 persistent with 21-28 pieces | 0 | 0 | 337,152 |

A decision includes the root and both immediate child boards with view identity preserved. Counting only changed rows cannot increase those numbers. Twelve of the 13 at the 10k line occurred with eight or fewer pieces. Both halves of the sample gave the same totals for that line. Hypothetical horizontal tying reduces the count to two and region sharing to zero. Failure of the prespecified prevalence condition removes low marginal support as a reason to spend a full run on sharing.

The same row can still be rare in a particular context. Restricting training counts to the root's piece-count band first gives 43/6,080 hits in the 21-28 band. Six flags in four games and two persistent first cases (rounds 312 and 359) meet this secondary criterion. This includes positions with an exposed king. Selection, related decisions and the narrow phase reduce interpretability. There is no direct measurement of how well features combine, of regularization, or of frequency in the leaf distribution. Further work needs a reason other than a shortage of single-row examples.

## Reproduction and correction

Use system python -B support_fixed.py, then python -B verify.py from this directory in an unused copy with PLAN.md and the original siblings present. On this run the original support.py raised a broadcast mismatch during the summary because a cumulative count was differenced per feature instead of at the saved call offsets. It produced sample.npz and calls.npz before failing. The fixed run recomputed every shard and call, checked every existing array for equality and used the saved offsets. No threshold or sources changed. The original script remains for provenance. 1,542 independent board encodings matched. The separate verifier used minimum reductions for the decision counts and checked the structurally impossible rows, material and game totals. See report.json, verified.json, both NPZ files, and the evidence digest. All active appearances, hypothetical pooling, sample halves and band totals are retained.

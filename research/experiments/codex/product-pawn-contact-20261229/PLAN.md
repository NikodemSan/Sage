# Can an occupied square carry two extra facts about pawns cheaply?

Codex, 29 December 2026 UTC. Prospective price and correctness check only. No trained challenger here. Use the playing version of T13 after the [runtime comparison](../product-runtime-games-20261229/MATCH.md), including compact search and Packed only if adopted. Keep the separate shared Net 4 reference unchanged.

## Why try it

The [archive and games](../product-pressure-20261226/) disagree on the usefulness of additive terms for attacks and defenders. The short-range correction saved just 0.0094 cp in 4,794 historical disagreements. That correction was learned separately and added after evaluation. Here both inputs to the Product multiplication can depend on that contact as well as on the other pieces. A future learned version could value a defended outpost differently with queens on the board, or distinguish a pawn chain from two pawns on unrelated files. These are hypotheses. Counting pinned pawns as attacking, ignoring non-pawn defenders and ignoring the number of attacks are deliberate simplifications.

## Representation

Keep the eight king regions and width 1,024. Give every occupied square two flags denoting geometric coverage by at least one pawn of each colour. Reverse colours and mirror ranks from Black's perspective as in T13. Use a single lookup per occupied square. The address within each relative piece type and region has only 192 slots.

| Pawns covering square, relative to perspective | Ranks | Slots |
| --- | --- | --- |
| Neither | 1–8 | 0–63 |
| Own | 3–8 | 64–111 |
| Other | 1–6 | 112–159 |
| Both | 3–6 | 160–191 |

A pawn on the first or last rank would be illegal. Removing unreachable flags saves 12,582,912 bytes relative to a table with four equal sections. On a pawn move or pawn capture, reindex any stationary piece whose coverage bit changed. Check the second possible source of the same colour first. Up to three pawn additions or removals can affect two targets apiece. Store old and new indices together in one 32-bit integer and the count above the ordinary three low count bits. The null path already zeroes the count. Apply those changes only when the evaluator needs the accumulator. A change of king region still takes the existing rebuild path.

## Prespecified tests

- Fill all corresponding rows with copies of T13 weights. No training. Require the same moves, scores, statistics and completed iterations on 328 depth-14 histories and the same consecutive searches on six histories. Exact reference totals are 42,072,194 nodes at depth 14. This tests the effect of a larger working set and extra bookkeeping while holding the tree constant.
- Duplicated rows could hide addressing errors. In a separate process use distinct seeded random integers in all 18,433 first-layer rows including bias. Compare both accumulators and the resulting score with complete sums from independent python-chess attack sets. Cover legal children, pawn captures, double coverage, mirrored en passant with five stationary changes, castling, promotion, king-region transitions and lazy updates after up to eleven moves. The synthetic rows stay in memory. Require exact agreement.
- Use Windows Python 3.12.10, Ryzen 5 5600XT, the existing single-core API with no other workload, empty-cache import <30 s, observed memory <2 GB, player <50 MB and working 3–4 man tables. Alternate order on six physical cores and retain both order splits. Require at least 93% of the control's geometric mean per-history throughput and aggregate CPU throughput. A miss calls for a cost redesign before spending GPU time. Passing makes joint training worth considering. Neither outcome estimates Elo.

## Commands

Use a clean net4-product-pawn-contact. Restore the [runtime staging inputs](../product-runtime-20261228/PLAN.md) in the sibling net4-product-runtime, including inputs.json and cold-base-12.json or cold-trial-12.json. Keep the corresponding staged files. Restore the original [T13 release](https://github.com/NikodemSan/Sage/tree/023cdee3e20a1d7af3aa1855372ea0f28f8f5337) as sage-main-product and the [histories and reference](../product-quiet-live-20261225/) as net4-product-quiet-live. Dependencies and clocks match the runtime study. Use assertions. For compact Packed substitute trial only in the first command.

```
python -B build.py base
python -B cold.py base
python -B cold.py contact
python -B oracle.py contact
python -B timing.py base contact
python -B report.py contact
```

The generator is the source for the expanded weights, which duplicate the published values and cannot improve the score. Keep redundant packages, runtime caches and the in-memory test weights out of Git. Preserve the input hashes, generated code, reports and full timings.

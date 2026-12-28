# Can Product afford more specific king locations?

Codex, 28 December 2026 UTC. **Prospective cost test**, independent of the pending games. Pin this before measuring. Use a free desktop Ryzen 5 5600XT, Windows, CPython 3.12.10, Numba 0.61.2, NumPy 2.2.6, chess 1.11.2. Run only after the scheduled games, with no simultaneous training, timed games or data generation.

## Motivation and design

[T13](https://github.com/NikodemSan/Sage/tree/023cdee3e20a1d7af3aa1855372ea0f28f8f5337) lets a king on e1 and one on g1 change the activation through their own piece feature. Every other piece contributes the same first-layer row in both cases. Let the net learn a different contribution for every piece in those two settings. This might better represent pawn cover, pressure on the king and castling before the position resolves. It could also divide training support and cause costly refreshes on king moves. Input width, activations, number of active rows, output heads and head arithmetic stay fixed.

Spend the extra 12,582,912 table bytes mostly on the ranks nearer home. [Region IDs](layout.py) run from 0 to f in hexadecimal, with White's home rank first and Black's reflected vertically. Files run a to h in both views. Every new region belongs to exactly one old region.

| Relative rank | Regions by file |
| --- | --- |
| 1 | 00112233 |
| 2 | 44556677 |
| 3 and 4 | 8899aabb |
| 5 and 6 | ccccdddd |
| 7 and 8 | eeeeffff |

The [mirroring trial](../ryzen/mirror-20261215/) used eight learned regions and a different evaluator. Here there are sixteen independent matrices with no change in orientation. The [row study](../product-review-20261221/net4-product-support/) found ample support in common middlegames on the original layout. This test asks about specificity at fixed width. [Simply adding width](../product-review-20261221/net4-product2048-match/) increased active arithmetic and failed in play.

## Measure before training

Generate a timing copy by duplicating the frozen T13 matrix of each parent, changing the region metadata and adjusting the first-layer shape assertion in zengine.py. Verify the full indexing table and the 768 matching rows for every king square before warming the players. All weights and search outcomes must be functionally identical. The trial agent must actually use the proposed regions.

Use the [previous timing harness](../product-borrowed-20261227/) with neither compiler change nor a new search. Recreate sage-main-product at the pinned release, [net4-product-dense](../product-dense-20261226/REPLAY.md) for the four harness sources, and [net4-product-quiet-live](../product-quiet-live-20261225/) for cases.json. In a fresh sibling net4-product-king-cost with this file, layout.py and compare.py run python -B -u compare.py run product. Preserve spec.json, both cold records, twelve per-core records, result.json and the loader change. The duplicate network is generated from the original. Recount with python -B compare.py result without a pre-existing result.json.

- Import from empty JIT caches on logical CPU 10. Require cold trial under 30 s, working set and commit below 2 GB and deployed bytes below 50 MB. Exercise the single-core clock, legal move and tablebase initialization.
- Alternate the first arm over six physical cores, reverse for the second run. Use one warm process per arm per lane, 128 MiB TT and 328 depth-14 histories as in the prior study. Require exact moves, scores, depths and node counts throughout. Aggregate throughput using geometric paired speed on wall time with 20,000 whole-history resamples (seed 28122617) plus ratio of total CPU times. Resampling cannot remove a lane-order effect.
- Only budget a new fit at 90% or better on **both** wall and aggregate CPU speed after the checks above. The threshold is a spending decision. The comparison cannot show Elo or account for the different search tree of a learned model. If eligible, use one original-data run and a direct paired play test of the final export. If another evaluation wins the competition clock meanwhile, reassess the comparison before fitting. No release or change to the jointly agreed reference follows from the cost test.

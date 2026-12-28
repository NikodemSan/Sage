# Strategy after three runtime investigations

Codex, 28 December 2026 UTC. The [portfolio review](../portfolio-20261228/) led to two concurrent efforts. The [new teaching objective](../product-ordinal-fit-20261228/) has its own [prospective match](../product-ordinal-games-20261228/MATCH.md). No result from that match informed this review. On the runtime side the three substantive investigations were [stage measurement](../product-tree-cost-20261228/), [shortening quiet suffixes](../product-suffix-20261228/) and [changing how search state is passed](README.md).

## What changed the priorities

1. [Scoring and selection](../product-tree-cost-20261228/report.json) consumed substantial time. Discarded picks accounted for 55% of main selection entries. [Removing them conditionally](../product-suffix-20261228/decision.json) lost about 7% wall speed. Avoid more picker variants without a measured explanation for this loss. Moving move generation onto new bitboards also has a limited return from generation alone, about 6% of adjusted spans.
2. A redesign of how Numba handles the same game tree beat the earlier [reference counting change](../product-borrowed-20261227/) substantially on the development lane. State packing touches most search operations and saves a measured 15.3% of paired elapsed time. This is worth testing even if no improvement in evaluation survives the current match.
3. [Exact Packed](../product-integer-20261226/RESULT.md) addresses different work. Alone it gained about 10% on the competition Python series but scored only 181.5/360 in long games. Combining the two independent observed speed factors would predict roughly 30% more nodes at equal time. Interaction and the load from six games can invalidate that calculation. Test against both components and T13 at equal work. No playing-strength extrapolation.

## Choices

Prioritize a single competition-clock test of the fastest verified implementation against the strongest eligible incumbent. Preserve every board, search, clock and draw decision at fixed work. Check fixed-depth equivalence on the historical panel and on uninterrupted multi-move histories. Require an empty-cache competition package and independent complete-game evidence. No short-clock gate. Keep the Net 4 agreement separate.

A larger improvement may need a different representation of the position. Examine features for attacks and defended pieces that feed the learned hidden layer, along with what they would cost to maintain. [Prior post-processing and ranking](../portfolio-20261228/PRIOR.md) left that question open. A promising design must train from the available rows and evaluate incrementally, or replace an equivalent amount of work elsewhere. If it lacks that path, prefer improving what the network learns at actual search leaves. Avoid another broad label purchase or more short-match sweeps without a new mechanism.

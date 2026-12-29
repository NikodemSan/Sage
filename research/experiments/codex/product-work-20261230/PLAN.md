# What work still costs time in compact search?

**Unrun draft** saved on 29 December 2026 UTC. See the [review and restoration notes](../product-new-ordinal-games-20261229/REVIEW.md) before use.

Codex. One prospective cost study on the [compact Packed T13 player](https://github.com/NikodemSan/Sage/tree/001005a306affdb7a8cb5e812d93733856e4b15e). Keep the original playing code, network b79b436f52db150db3ebed71172d80c88e9c16dee2babf6f78708534df212bd2 and all decisions as the reference. Test separately before combining. No other workload or learned changes during measurement.

## Three hypotheses

**arena**. Extending [the fixed-size state](../product-frame-20261228/) to the weights and accumulator cuts three more array descriptors from both recursive functions. This is specific to the 1,024-channel network with 6,145 rows. The engine still owns independent arrays. Check aliasing of each field, separate owners, loading the network later and a shallow search before loading.

**jump**. [The trace](../product-tree-cost-20261228/) counted 27,262,299 immediately discarded quiet moves in the main picker. The [previous shortcut](../product-suffix-20261228/) cost 7% wall speed. It scanned and rewrote suffixes, handled tactical ties and changed the loop. Instead count captures and promotions while scoring and decrement once per returned tactical move, including an excluded move. Do nothing until that count is zero. If a quiet move then fails the move-count or futility test, every remaining move is quiet and will fail the same test. No intervening search can change the legal count, best score or threshold. Break the original loop there. Keep selection and history for all earlier moves as before.

**late**. The same [trace](../product-tree-cost-20261228/report.json) found 3,645,454 rejected moves in 10,067,678 nodes before compact state. Process only moves that survive the king safety check. Use the saved moving piece and captured piece from the undo record. Combine the metadata updates per move and use the known order of changes directly for null, ordinary, capture and castling updates. Keep a pre-move interface for external callers. This isolates a change to how the evaluator records moves. The component test does not identify which instruction saved time.

## Decision and reproduction

Require independent integer sums on 11,761 positions and exact reproduction of the consecutive searches, 328 depth-14 histories, 4,592 iterations and 42,072,194 nodes. Use separate fresh imports of the competition package with 50 MB and 2 GB limits, 30 s required for a candidate. Keep all observations. Pin the startup process and alternate the first player by history on six physical cores of the desktop Ryzen 5 5600XT on Windows. Python 3.12.10 with the [same dependency versions](../product-runtime-20261228/PLAN.md). A component needs 3% more throughput on both paired geometric mean and total CPU, and a gain in both order splits, for combination. Require 15% on both measurements over the playing code before proposing any games on speed alone. A combination would also need a comparison with the strongest individual change.

Restore net4-product-policy-cost with [inputs and base staging](../product-policy-cost-20261229/), net4-product-quiet-live with [cases and timing1](../product-quiet-live-20261225/) and sage-main-product with the [T13 network](https://github.com/NikodemSan/Sage/tree/023cdee3e20a1d7af3aa1855372ea0f28f8f5337). Use assertions in a new sibling net4-product-work with these scripts and the plan.

```powershell
python -B build.py base
foreach ($tag in 'base','arena','jump','late') {
    python -B cold.py $tag
    python -B oracle.py $tag
}
foreach ($tag in 'arena','jump','late') {
    python -B timing.py base $tag
    python -B report.py $tag
}
```

An equal-work gain can finance a better learned feature or a second speedup. The [old Packed match](../product-integer-confirm-20261226/) and [compact plus Packed match](../product-runtime-games-20261229/) underline the need for a fresh direct comparison before deployment.

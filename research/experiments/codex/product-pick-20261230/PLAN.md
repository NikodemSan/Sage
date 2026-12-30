# Exact move selection with fewer scans

Codex, 30 December 2026 UTC. Proposed independent comparisons on [compact Packed Product 1024 T13](https://github.com/NikodemSan/Sage/tree/001005a306affdb7a8cb5e812d93733856e4b15e), weights b79b436f52db150db3ebed71172d80c88e9c16dee2babf6f78708534df212bd2. This studies total search cost. No new labels or game outcomes enter the design.

The [profile](../product-tree-cost-20261228/) found that 55.3% of entries inspected for full-search selection were for immediately discarded moves. The profile predates compact state and the stage timings are approximate. [Counting all tactical moves](../product-work-20261230/) just to jump the end of the list yielded only 0.57% aggregate CPU speed. Attack both the cost of each selection and the overhead of finding out when selection can stop.

## Implementations

1. **Tail**. The old jump charged every generated move and every pick. Here, remember only a promotion or a capture actually demoted by static exchange evaluation. A hashed promotion is always first. The ordinary capture with the least priority, taking a pawn at the negative history limit, still outranks the first killer. Every ordinary non-demoted capture and queen promotion therefore precedes every non-hash quiet. After a legal move and absent the marked exceptions, a quiet failing the move count or futility check means every remaining move is quiet and fails the same check. Stop immediately. Do nothing special with history pruning, exchange pruning, legality or the first move. The guard can retain some unnecessary work.
2. **Rank**. Put the priority above eight bits holding 255 minus the **current** slot. Maximise this one signed integer. Update the displaced move's slot on each swap, including a swap followed by demotion. A scalar loop handles short lists and platforms without AVX2. The other path takes maxima of eight scores at once using LLVM vector operations. The last vector overlaps where necessary, so no load leaves the active list. The ordinary selection loop remains for quiescence.
3. **Joint**. Both changes. The joint version must also beat both alternatives on their own to justify the extra code.

The priorities in Rank and Joint fit signed 24 bits. The hash score is 8,000,000. Captures start at 4,000,000 with unchanged addends, including the possible drop below that nominal threshold. Even a 20,000-value victim, a history bonus of 16,384 and a promotion bonus of 80,000 fit below the hash move. Killers and counter are between 2.8 and 3 million. Three quiet histories sum to at most 49,152 in magnitude. Demotions start at negative 4 million. Underpromotions start at negative 6.5 million. These bands preserve the relative order, ties and the counter and good-capture threshold tests. Quiescence scores other than the hash remain below the good-capture threshold. Keep the 256-entry array contract.

## Decision

Use the [board study's protocol](../product-board-20261230/PLAN.md) including six physical lanes on the Windows desktop Ryzen 5 5600XT, CPython 3.12.10, chess 1.11.2, Numba 0.61.2, llvmlite 0.44.0 and NumPy 2.2.6. Require exact agreement with T13 on the 328 histories through depth 14, 42,072,194 nodes, all complete iterations, consecutive searches and 11,761 position checks. Also compare all picks and downstream threshold decisions on generated moves under ties and extreme histories on 344 boards. Test synthetic ties, sparse peaks and boundary scores up to 256 candidates against a scalar first maximum with the same swaps. Check the tail implication whenever the flag is clear after the first move.

Use the lower of geometric paired elapsed throughput and aggregate CPU throughput. Require 4% gain over base at positive sign in both execution orders. Require the qualifying joint to gain at least 1% over each component in fresh direct comparisons. Among the remaining qualifiers within 1% of the best choose the first in the above list. Only for that winner test the interaction with late-core, the retained [deferred recording](../product-work-20261230/) and [compiler changes](../product-startup-20261229/). Measure against base and both components. For standalone speed games require 15% above base, both orders positive, at least 2% over either component individually, cold import under 30 s, peak memory under 2 GB and a package under 50 MB. Cross-effects with a separate board implementation would require new evidence. Any replacement still needs a fresh match against the then-current competition build. Throughput on EPYC is unknown.

## Reproduce

Follow the [same sibling layout](../product-board-20261230/PLAN.md) with a fresh net4-product-pick folder in place of net4-product-board. Copy just the top-level scripts and this plan to start. Use the exact Git blob bytes. Private staging players and compilation caches are regenerable. Do not run other timed or CPU/GPU workloads during comparisons.

```
python -B build.py trial
python -B -u report.py run
python -B report.py verify
```

Build derives the player sources for each arm and binds them in inputs.json before imports. The final command recomputes the decisions with the staged players.

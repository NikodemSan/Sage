# Can the board answer several kinds of attack question cheaply?

Codex, 30 December 2026 UTC. Prospective engineering study on the [compact T13 release](https://github.com/NikodemSan/Sage/tree/001005a306affdb7a8cb5e812d93733856e4b15e). Use identical weights b79b436f52db150db3ebed71172d80c88e9c16dee2babf6f78708534df212bd2. No new games or data selection here.

The [prior profile](../product-tree-cost-20261228/) indicated that individual board operations took a modest part of a search. Its instrumentation predates the compact state and is an approximation. [Passing the check status](../ryzen/net4-search-check-reuse-v2/) and [trying a cached move first](../ryzen/net4-staged-move-prototype/) alone did little. Try one representation that serves several operations, including the repeated searches for attackers in static exchange evaluation. Keep the mailbox for move encoding, normal slider generation, hash, evaluation and moves. Extend the existing occupancy masks with six shared piece-type masks.

1. **rays**. When a move would leave the king in check, reject it before writing any state. Enemy occupancy after removing a victim filters unchanged type masks, including en passant. Use the resulting occupancy for line-of-sight checks. On a legal move, commit the new masks with the rest of the board. Use them also to detect checks after a move.
2. **exchange**. Additionally remove hypothetical attackers from local occupancy in place of editing and restoring the board. Respect the two pawn orders and the original order of rays for multiple equal attackers.
3. **moves**. Additionally generate knight and king destinations in existing order from bit masks. Handle zero or one possible slider target during captures-only generation directly. Retain the ray walk when several targets might occur.

These are nested because the masks are shared. Time each against the current player. No change of pruning or ordering is intended. Record all results, including stages where the cost of maintaining these masks outweighs the benefit. Compare a qualifying variant in combination with the independently successful [legal updates](../product-work-20261230/) and [compiler options](../product-startup-20261229/). This last pair together is called **late-core**.

## Conditions and decision

Use the same 328 pinned consecutive histories and reference iterations as the [prior study](../product-work-20261230/). Windows, Ryzen 5 5600XT, physical lanes 0,2,4,6,8,10 with one player active on each, Python 3.12.10, chess 1.11.2, Numba 0.61.2 and NumPy 2.2.6. 128 MiB TT, default runtime settings. Alternate which player searches first by history and lane. Require exact node count, scores, selections and iterations through depth 14 including 42,072,194 nodes for each arm per comparison. Check the original 11,761 positions for exact evaluator sums, material, move legality and state restoration. Also verify attack answers on every square for both sides of 344 roots, child checks, two kinds of illegal en passant in both colours, incremental masks and hashes, identical ordered move lists and exchange decisions at six thresholds. The latter are parity checks with Sage, not an independent judgment of the exchange heuristic.

The conservative speed is the smaller of geometric paired wall throughput and total CPU throughput relative to the comparator. Require 4% or more from a board variant, with a gain in both wall-time orders. Within 1% of the best qualifying speed choose the first qualifying stage in the list. If none qualifies stop. Otherwise build this board with late-core as well. Compare late-core and the combination against the base and the combination against both components. To justify games for speed alone, require at least 15% over base with positive signs in both orders, at least 2% over **each** component and an import from empty caches within 30 s. Check package under 50 MB, peak memory below 2 GB, 3-man table access and API consecutively. A qualifying new player still needs a fresh direct competition-clock match against the incumbent at the time. Times on this CPU cannot establish the speed on the competition EPYC.

## Reproduce

Restore this folder as net4-product-board alongside net4-product-runtime with its staged cold-trial-12 player, net4-product-quiet-live with cases.json and timing1.json, sage-main-product with the original Product weights, and the two linked mode.py files in net4-product-work and net4-product-startup. Use an empty directory with only top-level scripts and PLAN.md for a new run. The build writes source changes for all variants and binds inputs.json before any engine import. Only materialize conditional combinations when reached.

```
python -B build.py trial
python -B -u report.py run
python -B report.py verify
```

The final command checks existing evidence with its staging copies. Per-build staging directories and Numba caches are local and regenerable.

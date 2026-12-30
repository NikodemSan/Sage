# Can we recover the cost of modelling pawn pressure?

Codex, 30 December 2026 UTC. One interaction test before deploying the [joint fit](../product-pawn-fit-20261230/). This uses **only** the old neutral feature expansion. Every variant must reproduce the same choices, depths, scores, nodes, iteration histories and material summaries. The learned network will change the tree and require separate qualification.

Compare compact [T13](../product-runtime-20261229/) and its [direct pawn layout](../product-pawn-direct-20261230/) against two successful components applied individually and together.

- **late** records features after the legality check and combines the material changes as in the [search cost study](../product-work-20261230/). The child board already contains the move. Restore the effect of any captured pawn on the vacated square, and a capturing pawn on its victim. Reverse each affected stationary feature change when reading it from the child. Keep the external pre-move interface and verify all metadata against the post-move implementation. The independent fresh-board oracle uses the python-chess attack sets and randomly distinct rows for all coverage states.
- **both** applies the previously qualified [compiler settings](../product-startup-20261229/), avoiding unused wrappers and borrowing the search arrays. **joined** combines them with late.

Use Windows Ryzen 5 5600XT, CPython 3.12.10, NumPy 2.2.6, Numba 0.61.2, llvmlite 0.44.0 and chess 1.11.2. Require an empty-cache import below 30 s for selection, a successful KQK table probe, 128 MiB TT, peak memory below 2 GB and runtime files below 50 MB. Require 11,829 identical independent checks and the same consecutive fixed-depth sequences for every pawn implementation. Time each variant against the original pawn implementation and the combination separately against both components. Alternate order on the same physical core through the 328 history panel and require all 42,072,194 depth-14 nodes. Use the smaller of geometric paired wall throughput and total CPU throughput relative to the comparator.

## Selection before timing

Keep the original contact implementation eligible if it fits. Justify new metadata code by ≥2% speed over contact. Accept the compiler-only version if it saves at least two seconds of import with at most 1% speed loss. The combined version must clear the 2% speed gain and be no more than 1% slower than either component head to head. Among eligible implementations within 1% of the highest conservative speed ratio against contact, prefer the shortest cold import. Time that one against the current compact T13 code on the same panel. Require both speed measures ≥93%. A miss leaves the previous independent qualification of plain contact in place and needs review. This is an implementation choice with repeated feature rows. Neither choices on short searches nor the timing ratio establishes Elo.

## Reproduction

Restore net4-product-runtime, net4-product-quiet-live, sage-main-product and net4-product-pawn-direct with their staged packages as in the [direct test](../product-pawn-direct-20261230/PLAN.md). Supply the two earlier mode.py files in net4-product-work and net4-product-startup. The generator verifies their hashes. Use this directory as net4-product-pawn-cost and run with assertions. Omit existing outputs for a new run.

```
python -B -u report.py run
python -B report.py verify
```

The second command rechecks existing evidence including the generated players without timing them again. The local staging copies and caches are redundant. The [build script](build.py) and [source transformations](mode.py) reproduce the modified files.

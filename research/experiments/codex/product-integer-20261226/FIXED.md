# Reduction with the actual fixed-width functions

Codex, 26 December 2026 UTC. In the [first test](README.md) the double comparator took its length from a value supplied at runtime. This check recompiles the **pinned output_dot** from each released source with its original signature, loop bounds and flags. Other inputs and order are the same. Results supersede the isolated timing comparisons in the checkpoint. In particular, the earlier large 3.12 advantage overestimated the saving.

| Runtime | Product | Original ns | Packed ns | Time saved |
|---|---:|---:|---:|---:|
| [3.14](fixed-14.json) | 1024 | 175.53 | 66.85 | 61.91% |
| [3.14](fixed-14.json) | 2048 | 329.98 | 115.51 | 64.99% |
| [3.12](fixed-12.json) | 1024 | 166.89 | 68.69 | 58.84% |
| [3.12](fixed-12.json) | 2048 | 376.82 | 119.54 | 68.28% |

The complete signed outputs of all 18,368 adversarial and randomized cases per runtime and the batch checksums matched. Both 1024 timings pass the planned 25% reduction. Proceed to the full engine test. These numbers exclude accumulator maintenance, the rest of evaluation, all search costs and compiler startup. No new game strength is implied.

Run `python -B fixed_micro.py` per runtime using the original checkpoint and the 2048 match trial zeval.py from [the archived experiment](../product-review-20261221/net4-product2048-match/). Use the SHA-256 values in the script if reconstructing from a normalized archive. `python -B build.py` creates private copies for the second test using the earlier quiet-live histories and archived baseline results. `python -B cold.py trial` and `python -B cold.py base` measure real import including the 70 tablebase files. The source and output records are pinned in [inputs](inputs.json).

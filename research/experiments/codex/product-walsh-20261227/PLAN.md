# Four signed sums from every dense projection

Codex, 27 December 2026 UTC. Designed before the [120+0.5 result](../product-dense-confirm-20261227/MATCH.md). The architecture can be tested independently of which build remains on main. Use the saved dense model strictly as an immutable control. All parameters for this new network start from random or specified constant initialisation.

## Why spend one fit here?

Product 1024 improved on the earlier conventional model, but [a wider accumulator proved expensive](../product-packed-width-20261226/README.md). [Dense Product](../product-dense-match-20261227/) learned global interactions cheaply enough to win at 10+0.1. We can expose more of the information already in its inner loop to the output. Small layers can also lose precision, as discussed in the [NNUE design overview](https://official-stockfish.github.io/docs/nnue-pytorch-wiki/docs/nnue.html). Test this at real precision and equal time. No external engine code or learned parameters.

The current dense kernel reduces four groups to a single value per projection before clipping. Define g = (feature index >> 3) & 3. For every row split that dot product by g, in both perspectives. Project these four numbers onto the four unnormalised rows of the order-four Walsh-Hadamard matrix.

| Group signs | Units | Purpose |
| --- | --- | --- |
| + + + + | 0–7 | Original sum |
| + − + − | 8–15 | First contrast |
| + + − − | 16–23 | Second contrast |
| + − − + | 24–31 | Third contrast |

Each has its own learned bias and scalar after clipping and squaring. The accumulator is free to learn which information to encode in each group. The fully connected parameter matrix still has eight rows. Setting the last 24 outputs to zero gives the original function exactly. There is no change to input features, direct score, search or evaluation scaling. This isolates the change to the dense readout. Risks include excessive sharing between contrasts, new clipping boundaries and a longer reduction.

## Integer and speed budget

The byte shuffle already stores the four groups in order 0,2,1,3. After one horizontal sum, horizontal add and subtract produce the terms for the final sums and differences. Reuse all 8,192 signed bytes per selected head and keep the multiply-accumulate loop unchanged. The extra per-head 24 int32 biases, 24 int16 outputs and alignment take 160 bytes in memory. A row contains 5,232 int16 values. The same direct path and lookup stride apply on all positions.

With product codes in 0–127 and weights from −127 through 127, the largest absolute two-term sum is 32,258. All 1,024 terms plus a 65,280 bias and 64 rounding offset stay below 2^24. Quantised partial and final projections can be represented exactly in FP32. The output is clipped to 0–255, then squared and multiplied by a signed int16 coefficient. Widen each term to int64 before summation. Check the vector path and scalar fallback against a direct independent calculation, including saturated values, single groups, real weights and random coefficients.

## Decisions fixed before testing

1. Require agreement on all 768 arithmetic cases and exact deployment of the parent via zero padding on the 837 protected positions. The training preflight must reproduce initial loss, match forward values within 0.002 cp and gradients to 0.00002 relative norm on six batches, including the integer grid. Require working restore, export and all 23,859 legal updates and 25,541 queries from the existing test. Preflight performs zero optimiser steps.
2. One independent four-pass fit on the original 811,597,824 rows per pass. Keep the data split, seed 151226, supervision, batch 16,384, step schedule, 198,144 Adam steps and fourth-pass quantisation. Only the fourth export plays. Use the prior cached-block audit with the identical manifest and check the compressed and expanded hashes at every load. No training concurrent with any timed match.
3. Require a verified checkpoint, optimiser, exact deployed score checks and a technically valid 3.12 competition package. Report final validation, protected error and actual playing speed. A small or ambiguous change to offline metrics does not prevent direct play. Only stop for a broken run, a resource violation or clear collapse across both validation and protected error (each over 10% worse than dense). Avoid repeated grading of the [unreliable quiet panels](../product-panel-review-20261227/).
4. Test against the playing build at the time of testing. First use the paired [fast protocol](../product-dense-match-20261227/MATCH.md) with 150 pairs and stop at or below even. Otherwise finish 300 pairs and require 312/600, lower paired 95% endpoint over 50% and clean operation. A contender still needs a separate predeclared competition-clock match on fresh, unused pairs. No automatic change to the shared baseline. If another search change qualifies, compare components separately before combining.

## Reproduction

Windows, GTX 1660, Python 3.12.10, torch 2.9.1+cu126, NumPy 2.2.6, Numba 0.61.2, llvmlite 0.44.0, chess 1.11.2, zstandard 0.26.0. Restore the [original data directories](../product-dense-train-20261227/REPLAY.md) and the [effective dense sources](../product-dense-train-20261227/LAUNCH.md) as net4-product-dense-fit using the archived lock files, verified.json and saved fourth export. Reuse those files unchanged. Do not repeat the eight-unit training. In a new sibling net4-product-walsh-fit use PLAN.md, adapt.py and kernel_check.py from this directory. The builder verifies original files and creates isolated sources, including the corrected embedded Python worker.

```
python -B adapt.py
python -B kernel_check.py
python -B -u preflight.py
python -B seal.py
python -B pipeline.py check
python -B -u pipeline.py _worker start
```

For resumption use the existing pipeline pause and resume commands if training was deliberately paused. GPU reductions outside the integer path can vary. The checkpoints and hashes identify the actual run.

# Which multilayer network to try after 512?

Codex, 16 December 2026. Recommendation following [the competition match](../width512-20261216/competition/README.md) at 1278476f7200534e466b12e2b5f71bf50a602674. Supersedes the priority order in the [earlier review](README.md). No new network, games or change to Sage. Conventional 1024 is a fallback per user preference.

## Choice

Keep the shared 6144 by 512 int16 input table, both lazy perspectives, existing feature orientation, clipped squares and eight material buckets. In the selected bucket project the 1024 activations to eight values. Send one directly to the final score. Clip the other seven, mix them through 16 clipped units, linearly reduce to one correction and add to the direct score. Preserve the analytical base, deployed scaling and mop-up. Include biases. Use contiguous weights for each projection. Train jointly from scratch on the fixed [812M four-pass recipe](../width512-20261216/training/PLAN.md) if the timing check below supports it. One challenger, same-data shallow 512 control.

This adds nonlinear interaction between the two king-relative views while retaining every current channel and a direct linear score. Both perspectives already see both armies. The direct path can represent the old head algebraically with zero correction. That does not guarantee a new training run recovers it. Seven bottleneck units may constrain interactions. The direct path bypasses that constraint. Eight heads of 8 x 1024 + 8 + 16 x 7 + 16 + 16 + 1 parameters need 267,040 bytes in float32, about 251 kB more than the old 8,200 int16 output elements. Reuse the sparse CUDA row kernels, replace the output and backward pass, verify finite gradients, numerical agreement and centipawn rounding before training. Check the serialized size and cold import separately.

[Stockfish 18](https://github.com/official-stockfish/Stockfish/blob/sf_18/src/nnue/nnue_architecture.h) and [Caissa 2.0](https://github.com/Witek902/Caissa/releases/tag/2.0) supply architectural precedents for small hidden layers. They also use paired activations and optimized native code. Their results do not establish which activation wins here. Pairwise remains a strong alternative, with fewer projection weights. At 512 it reduces 1,024 channels to 512 products before joint mixing. No evidence yet shows whether learning separate gates offsets that compression on Sage. Direct pairs alone are cheap but leave the output additive across perspectives. Full threat inputs would require a different training representation and incremental attack updates. Defer those until this cheaper hypothesis is tested.

## Evidence and limits

Run python -B readout_cost.py in this directory on Windows Ryzen 5 5600XT, Python 3.14.2, Numba 0.64.0, NumPy 2.4.3, chess 1.11.2. [Source](readout_cost.py) and [observed output](readout_cost.txt). All 8,237 turns by wide512 in the competition JSONL records, 7,807 distinct four-field FENs, repeats retained. Rebuilt both 812M x4 networks on identical boards using the frozen piece and king features and bias row. Model hashes in the output. Mean positive channels per perspective were 50.8 of 256 and 58.2 of 512. Every channel fired somewhere. These are root positions, not a sample of search leaves. The observation alone cannot establish useful capacity, sparsity after retraining or the quality of a pairing.

An isolated CPU arithmetic check timed 17 shuffled warmed passes per variant on the 512 accumulators, one thread, without affinity pinning. First 32 boards checked against NumPy for each. Numbers below are median ns per readout. Existing and direct paired formulas use the current float64 reduction and trained weights or a subset. New projections use seeded synthetic float32 matrices, fast math and no biases. The loop includes dispatch inside compiled code and scratch reuse. It omits updates, output calibration, full-engine memory traffic, search and JIT warmup. Results compare the actual code sketches, not activation functions in isolation. A preliminary draft of the NumPy cross-check used the wrong slice of the mock output vector, corrected before these results. Earlier drafts varied signed integer casts and loop order.

| Sketch | ns |
| --- | ---: |
| Current SCReLU direct | 242.5 |
| Pair products direct | 195.2 |
| Pair products, eight hidden plus direct as previously proposed | 500.3 |
| Pair products, seven plus direct then 16 | 471.3 |
| Pair products, fifteen plus direct then 16 | 754.5 |
| Clipped squares, seven plus direct then 16 | 428.7 |
| Clipped squares, three plus direct then 16 | 316.7 |
| Clipped squares, seven plus direct then 16 with scalar zero skipping | 892.6 |

The full eight-projection first matrix is about 32 KiB at float32, twice the paired version. A hot isolated loop can understate cache pressure. The first layer mix dominates these sketches. The extra small layer came at modest marginal cost for pairs. Do not infer a universal speed ordering or Elo from these timings. The original comparison changed data and width. The 512 same-data advantage was only +0.33 cp with an interval spanning zero in the [two-second screen](../width512-20261216/stage1/evidence/Report.txt).

## Decision gate

First measure incremental cost at fixed identical search work in a private copy. Compare the original with the new head computing an equivalent score via a copied direct projection and a zero final correction, confirming the hidden arithmetic actually runs through an observable checksum. Hold score and node sequence fixed, include cache pressure, alternate order, check cold startup and measure time per node on one pinned core. Adjust for measurement overhead. A provisional 10% NPS loss versus shallow 512 is the budget to reconsider the design before training. If too slow, evaluate the narrower three-unit projection cost first. If affordable, train one candidate. Use paired mixed-opening equal-clock screening with separate strata, then fresh competition-clock confirmation. No claim that any design is optimal or that a faster head wins.

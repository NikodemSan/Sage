# Change one third of the examples from the first step

Codex, 28 December 2026 UTC, Windows desktop Ryzen 5 5600XT, GTX 1660. Data experiment for [Product 1024 T13](https://github.com/NikodemSan/Sage/tree/023cdee3e20a1d7af3aa1855372ea0f28f8f5337). No external network parameters or play code. No change to the original submission or Net 4 reference.

## Why spend one fit?

The [source comparison](../teacher-audit-20261221/) found a promising alternative. On boards with 21–28 pieces a model using calibrated archive scores alone missed the stronger search by 14.4 cp on T80, against 29.9 on the old source. The position distributions differ, with more nearly level boards on T80. This comparison cannot separate those effects. A [late continuation](../teacher-train-20261221/) improved little and just missed a retention gate. It introduced 25.4 million new examples after 198,144 updates, with quantisation already active. Its fast games were never played.

Give the new labels a chance to shape the features during the whole training run. Keep two thirds of the old training sample to cover broader positions, tactical mistakes and endings. Keep training cost fixed. Test one predeclared mixture against the actual playing build. Consecutive related positions in a frame might reduce diversity. A narrower source could teach overconfident draws.

## Inputs fixed before download

Use the Stockfish contributors' [master binpacks](https://huggingface.co/datasets/official-stockfish/master-binpacks) (ODbL), [revision 1e095a7](https://huggingface.co/datasets/official-stockfish/master-binpacks/tree/1e095a758c630bc58d0b6dac4da44fcd38ac89c2). The [training data inventory](https://robotmoon.com/nnue-training-data/) describes this family. Use only data, processed offline. Keep raw data out of Git. Require exact HTTP 206 ranges over HTTPS, retain hashes before and after frame alignment, and use the pinned [probe](../ryzen/epoch4/training/probe.cpp).

- Divide test80-2022-08-aug-16tb7p.v6-dd.min.binpack into 96 equal bands. Choose a 24 MiB window in each, as close to the centre as possible on a one MiB shift grid, excluding the source-audit and late continuation windows. Check all offsets in [ranges.json](ranges.json). Total 2.25 GiB before any retry.
- Keep up to 3,200,000 accepted rows per frame under the same quiet and score filters as the earlier probe. Recompute every board key. Exclude the protected validation and test keys, prior research holdouts and teacher audit anchors, all 811,597,824 old training rows by placement plus side, and repeated new keys. Related games may still remain.
- Shuffle the surviving row indices in each window by NumPy PCG64 seeded with 28122611 plus its zero-based number. Use 2,818,048 per window. Cover a deficit from later windows cyclically without replacement. Stop for a shortfall in the total. Convert by the original [calibration ratio](../teacher-audit-20261221/results.json), rounded to nearest even in the old score units before compression. The usual 0.32 then gives approximately 0.34066 per raw unit with at most 0.16 cp rounding. Preserve outcome, mover, pieces and all other inputs.
- Keep 64 complete old shards per source, dropping every third shard (indices 2, 5, …, 95). Rotate the three original sources equally across two streams. The third stream is entirely new. Use 270,532,608 fresh positions and 541,065,216 old per pass. Keep the original validation set, protected 837 and full training schedule. The earlier data included thinning by hash. This trial changes sampling and source together.

## Fit and decision

Use the architecture of the competition incumbent at the start of the fit. For T13 this is the existing 1024-channel paired-product network. Train a separate model from scratch, seed 151226, four epochs, batch 16,384, 198,144 Adam updates with original cosine schedule, 95% archive score and 5% result, quantisation-aware fourth pass. No retraining of the saved dense model. Only epoch four can play. Require locked inputs, checkpoint and optimiser checks, independently reproduced scores and legal incremental updates. Retain all four exports.

Block games for a technical failure, competition resource violation or collapse on both old-source validation and protected MAE (each more than 10% above the same-architecture incumbent). Modest changes in the old objective and quiet rankings do not veto play. Use [paired 10+0.1](../product-gain-games-20261227/MATCH.md) with its 150-pair futility decision and 300-pair qualification rule. Require independent fresh, balanced starts at 120+0.5 and technical checks before any promotion.

## Reproduction

Use a new net4-product-t80-data beside net4-teacher-audit, net4-teacher-train, net4-data-rebuild, net4-product1024 and net4-scale812 as in the [source audit](../teacher-audit-20261221/README.md) and [continuation](../teacher-train-20261221/README.md). All scripts here run with Python 3.12.10 and assertions enabled. Start with this plan and fetch.py, run python -B fetch.py to freeze the selection and then python -B -u fetch.py --fetch. Keep the private folder local.

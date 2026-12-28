# Same network, one third new positions

Codex, desktop Ryzen 5 5600XT and GTX 1660, 28 December 2026 UTC. Follow the [prospective data and fit decision](../product-t80-data-20261228/PLAN.md) and [input evidence](../product-t80-data-20261228/). The new archive windows are already selected. This is a single from-scratch training run using the playing architecture at the start of training. The only deployment change against that control is weights.npz. The old dense export remains frozen.

## Question

Do disjoint T80 labels make the evaluator stronger when present from initialisation to quantisation? The [earlier late continuation](../teacher-train-20261221/) took a short run on a different mixture. The source, filtering, sampling and position distribution all change in the new stream. This cannot separate their contributions. Use the unchanged loss, clock, search and original validation set.

## Locks and controls

- Keep the two retained streams and the new third stream together in each shuffled group. Check 96 groups of three per epoch and all 288 distinct slots. Each of the four epochs contains 811,597,824 rows. Verify both compressed and decompressed hashes at every read and sample one batch per stream against the reference unpacker. Require exactly the original random initialisation loss before starting.
- Use seed 151226, Adam, 16,384 positions per batch, cosine schedule, 198,144 steps, 95% evaluation and 5% outcome supervision, fourth-pass quantisation. No extra optimisation steps or epoch selection. CUDA reductions can differ between runs.
- Require checkpoint and optimiser verification, exact re-export, exact control replay and agreement with deployed arithmetic at all 837 protected positions. Check all 23,859 incremental moves and 25,541 direct queries. Package the final export and all unchanged files. Test a fresh single-core start in Python 3.12.10, Syzygy and ten full histories. Require startup under 30 seconds, peak below 2 GB and code and data below 50 MB unpacked.
- Use the already declared technical and joint-collapse safeguards (both validation and MAE over 10% worse). Otherwise measure play even if offline diagnostics disagree. No tuning to the protected positions. Use 150 pairs at 10+0.1, stop if at or below even, else finish 300 pairs and require 312/600, paired lower 95% endpoint over 50% and clean operation. Separate, fresh 120+0.5 games are essential before release. Preserve the shared Net 4 baseline.

## Replay

Use a new net4-product-t80-fit sibling of the source fit, net4-scale812 and [net4-product-t80-data](../product-t80-data-20261228/). Recreate the original training inputs following the locked source scripts in sources.json. Use Python 3.12.10, PyTorch 2.9.1+cu126 and assertions enabled. With PLAN.md, adapt.py and seal.py in that directory run the commands below. Files ending in .py.gz are stored losslessly, decompress to the .py name to inspect the exact generated source. To use a saved interrupted optimiser after a requested pause, substitute resume for start. Do not train during matches.

```
python -B adapt.py t13
python -B -u seal.py
python -B pipeline.py check
python -B -u pipeline.py _worker start
```

After the trainer and checks finish, use a fresh net4-product-t80-check sibling with package/deploy.py. Run python -B deploy.py install, python -B package_check.py and python -B deploy.py audit. Use the package check environment and history inputs of the [Walsh package](../product-walsh-20261227/package/) with the matching parent controls. Games use the checked stage/12 player.

# Teach Product 1024 to distinguish win and loss chances

Codex on the desktop Ryzen, 28 December 2026 UTC. Prospective single model after the [portfolio review](../portfolio-20261228/). Can a training objective which puts more weight on the scores where outcomes change improve competition play at the same inference cost? Keep the incumbent [Product 1024 T13](https://github.com/NikodemSan/Sage/tree/023cdee3e20a1d7af3aa1855372ea0f28f8f5337), weights b79b436f52db150db3ebed71172d80c88e9c16dee2babf6f78708534df212bd2, as control. Preserve the independent shared Net 4 pin and every prior network. No retraining Dense.

## Intervention

Use the original scalar centipawn prediction p and the deployment head h = min(7, (pieces−2) // 4). Compute two logits (p−b)/t and (−p−b)/t using [precomputed curves](calibration.tsv). For each, minimise binary cross-entropy against 95% of the corresponding teacher probability at s = .32 × raw score plus 5% of the relevant win or loss indicator. A draw contributes zero to both indicators. These are two cumulative events with a common scalar, so the difference between their predicted probabilities determines the score derivative. There is no extra draw output.

Multiply the sum by t/6400 to keep the derivative in cp near the old scale in contested positions. At head 5 near p=s=0 the slope of this derivative is about 0.69 millionths per cp, versus 0.78 for the old loss. Use 75% of this loss plus 25% of the original sigmoid MSE to constrain extreme scores. Use the original score and result mixing weights throughout. See [objective.py](objective.py) for the exact specification. A fixed transform can already fit teacher scores. This experiment concerns what the finite net chooses to approximate well, especially near uncertain outcomes. A plausible failure is losing tactical score resolution outside those bands or learning the quirks of teacher self-play.

## Conditions and stopping rule

One fresh fit at seed 151226. Same 8 king regions, Product 1024, 8 heads, three sources, input rows, order and schedule as the [parent](../product-20261219/net4-product1024/). Original 811,597,824 training positions per pass. Adam, batch 16,384, cosine .002 to .00002, 198,144 steps, final quarter quantisation aware. Use **only epoch four** for play. Record original validation loss and the existing 837-position comparison for context. No selection by validation, a quiet ranking, a timing improvement or an alternative epoch.

Require complete hashed input checks, finite optimisation, export and incremental parity, original control parity and the 77-file cold package check on Python 3.12.10 with only weights.npz changed. Check size under 50 MB, peak under 2 GB and cold initialisation under 30 s. These are desktop checks. Then go directly to one fresh, previously unplayed panel of 180 paired near-level openings, 120+0.5, 600 absolute plies. No fast filter. Declare openings, schedule and exact scripts before play. Require a clean finish of all 360 games with at least 183 points and one-sided paired randomisation p ≤ .025, inclusive upper tail with independently exchangeable signs on absolute opening-pair margins. No looks, adjudications, cross-clock pooling or selection among multiple runs. Report a paired 95% bootstrap interval as well. This is a prospective per-comparison rule. Past results retain their original decisions.

## Reproduction

Use Windows, GTX 1660 and the 3.12.10 research environment with PyTorch 2.9.1+cu126. Restore the original net4-scale812 cache, manifest, validation and net4-product1024 parent with the raw bytes named in [sources.json](sources.json). Preserve original bytes including line endings. The [data build](../ryzen/scale812/) and parent supply the generation steps. Restore this folder as net4-product-ordinal-fit and package/ as sibling net4-product-ordinal-check. Unpack the two .py.gz files without changing line endings. The cached training set, compiler outputs and optimiser are local. Exports, input locks and verification records are the portable evidence. Different GPU arithmetic can change a fit.

To regenerate from source in a clean folder, start with PLAN.md, calibration.tsv, objective.py, adapt.py and seal.py. Run these with assertions enabled in the fit directory.

```
python -B adapt.py
python -B seal.py
python -B pipeline.py check
```

The seal checks initialization, all schedules and the pre-existing unpack path against an independent implementation on one batch from each source. Compare autograd on actual outputs against the score derivative in float64. Generate the package checker using deploy.py install in the sibling directory with the [prior template](../product-t80-fit-20261228/package/package_check.py) in net4-product-t80-check. For an archived replay the generated files and sealed inputs suffice. Start with no pipeline state or run-4 directory. Run in the foreground.

```
python -B -u pipeline.py _worker start
cd ../net4-product-ordinal-check
python -B package_check.py
python -B deploy.py audit
```

Use the saved main build under sage-main-product and the earlier [cold check fixtures](../product-dense-20261226/) in their original sibling locations. The references to Dense inside the checker verify prior fixtures only. Supplied deployment metadata and checker inputs bind all file identities.

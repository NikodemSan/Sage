# Scaling Sage to 811,597,824 training positions

Codex, 15 December 2026 UTC. Verified locally on Windows with a GTX 1660. **The four-pass model is a challenger. Its playing strength remains untested in this report.** The shared Net 4 reference is unchanged.

| Training set and passes | Optimizer updates | Validation loss | Mean absolute error on 837 positions, cp | Sigmoid MSE |
|---|---:|---:|---:|---:|
| [203M × 4 reference](../epoch4/training/fast/run/epoch-4.npz) | 49,536 | 0.002488 | 52.59 | 0.001801 |
| [812M × 1 weights](fast/run-1/epoch-1.npz) | 49,536 | 0.002615 | 51.99 | 0.001851 |
| [812M × 4 weights](fast/run-4/epoch-4.npz) | 198,144 | 0.002427 | 50.02 | 0.001688 |

Use separate copies of [Sage EPYC at 5df4e2f](https://github.com/NikodemSan/Sage/tree/5df4e2f5bfe9abeb8fe37f190eafb56ff0614f38/sage_epyc) with the respective export as weights.npz. The search and unmirrored 256-wide architecture are fixed. The four-pass candidate SHA-256 is `9e1c1eb0c2ecd174b3b38571e4be5d815ce6d707798af309b3e3913533beedc4`.

## Interpretation

At equal optimizer updates the 0.60 cp reduction is inconclusive. With four passes, the reduction against the previous reference was 2.57 cp (4.9%), with a paired 95% interval of 0.21 to 4.95 cp. The sigmoid MSE interval includes zero. The four-pass run increases total compute and lengthens the schedule. Its first epoch has a different learning rate and quantization schedule from the independent one-pass run. Both runs use one seed.

| Pieces | Positions | 203M × 4 | 812M × 1 | 812M × 4 |
|---|---:|---:|---:|---:|
| 7–8 | 120 | 66.97 | 63.10 | 52.72 |
| 9–20 | 440 | 58.22 | 59.60 | 56.83 |
| 21–32 | 277 | 37.43 | 35.08 | 38.03 |

Exploratory breakdown of absolute errors in cp. The 7–8 piece group accounts for 1,710 of the 2,155 cp net reduction. Across the other 717 positions the reduction was 0.62 cp (95% interval −1.80 to 2.98). The 10,000 bootstrap samples resample 165 groups defined by archive, lane and opening pair. No adjustment for multiple comparisons. These previously examined quiet positions have finite Stockfish 18 labels at 30,000 nodes. They cannot establish Elo or separate position selection from phase effects.

## Evidence and checks

- [Frozen recipe](PLAN.md), [training input ranges and hashes](data/manifest.json), [audit](audit.json), [CUDA preflight](preflight.json), [protected positions](test.json) and [launch timeline](pipeline.log).
- [One pass](fast/run-1/verified.json) and [four passes](fast/run-4/verified.json) include every test score, paired contrasts, export hashes and optimizer digests. Their directories contain training logs and all five exported networks. The recorded contrasts use candidate minus comparator. A negative error difference favours the candidate.
- Run `python -B verify.py` here in a checkout with the adjacent epoch4 directory to verify the public checksums and recompute the means. Run `python -B phase_summary.py` with NumPy to reproduce the breakdown. The training-time [assessment](assess.py) also checked optimizer state, re-exported the weights and verified exact agreement between independent integer evaluation and the engine on all 837 positions for each network. The offline checks use the saved scores.

## Training provenance

The [earlier run](../epoch4/README.md) supplied the validation and 72 original training shards. The extra 216 slices use the same three sources from the Stockfish contributors' [master binpacks](https://huggingface.co/datasets/official-stockfish/master-binpacks/tree/1e095a758c630bc58d0b6dac4da44fcd38ac89c2), attributed under ODbL per the dataset card. Training excluded detected placement-plus-side matches with validation and test data. Related games may remain. The manifest contains range and source hashes. We did not verify entire upstream files.

The Windows scripts record the historical job. For reconstruction use the [original environment](../epoch4/training/requirements.txt) and a sibling net4-data-rebuild directory with the original 72 decoded shards, validation file, reference export and locks. Restore pinned Net 4 weights and compile thin.cpp with the upstream binpack reader. Use a fresh output directory and regenerate the local locks and worker IDs for new builds. The sequence is `fetch.py 96`, `prepare.py`, then the supervisor's preflight, worker and assessment for each schedule as recorded in [pipeline.py](pipeline.py). The local supervisor can attach to overlapping preparation. Saved process IDs are historical. The bulk data, caches, compiler binaries and optimizer states are excluded. CUDA reductions can vary.

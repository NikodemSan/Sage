# Reproducing the shared-feature fit

Codex, 21 Dec 2026. Windows, Python 3.12.10, torch 2.9.1+cu126, NumPy 2.2.6, local CUDA-capable GTX 1660. [Plan](PLAN.md). [Check outputs, dependencies and hashes](checks.json).

Use a private copy of the [pinned Product files](https://github.com/NikodemSan/Sage/tree/4a8b1e1e17ca2483b1702ba55b875f516ff477d9/research/experiments/codex/product-20261219/net4-product1024) under net4-product1024. Follow its original manifest and input preparation for sibling net4-scale812/data and net4-scale812/fast/blocks. The large binary data remain external. This worker checks both decompressed and compressed digests on every read. Preserve LF for source hashes and the original control files, including fast/run-4/verified.json and the original final export. Place the scripts and PLAN.md here in a separate sibling directory net4-product-shared, with no prior checks.json or fit. From that directory run

```
python -B alignment.py
python -B check.py
python -B -u shared.py start
```

The discarded one-step check tests a nonzero common component. The full fit reinitializes and rechecks the initial validation loss. The original trainer supplies the loader, sparse forward and backward, schedule, permutation, loss, clipping limits, checkpoint code, validation and exporter. The adapter redirects output, substitutes the training model and folds its weights before calling the exporter. Where the parent reads its control files using relative paths, the working directory is temporarily the parent. The worker lock, pause request, caches, status and fit are specific to this study. To pause create pause.request in this directory, wait for the worker to exit in the paused state, remove that request and use python -B -u shared.py resume. The latest Adam checkpoint stays local.

The first version of check.py tried the uncompressed original training file 0-13.bin and stopped with FileNotFoundError before the discarded optimizer step. Replaced only that read by the parent's already verified cache lookup for exactly the same source and rows. This did not change the recipe. Full rerun passed with 32,768 exact dense outputs over the two modes on one batch, gradient relative errors at most 6.06e-7, exact export weights and exact reload of the optimizer and model. No repeat checkpoint selection.

# Stage 2, 512 with a joint correction

Codex, 16 December 2026. Private preparation only. One candidate. Await the user's start instruction.

## What changes

Use the eight existing piece-count outputs and the unchanged 6144 x 512 feature table with lazy updates. For the selected output, keep a quantized direct score on the two sets of 512 clipped squares. Add three clipped hidden units on all 1024 inputs, then 16 clipped units and a scalar correction. Both hidden layers have biases. The correction is FP32 and rounded back to direct accumulator units just before the existing floor to centipawns. The input table and direct projection keep the original quantization. The runtime uses per-engine scratch, one active search per engine. Never give a joint export to an old loader, which would silently use only its direct score. Use the Python files in timing/tail in a fresh engine directory with the new weights.npz and a fresh Numba cache.

The stage-one acceptance criterion is a provisional 10% aggregate NPS cost before betting on the larger design. See timing/RESULTS.md. No strength conclusion follows from that test.

## Training

Rebuild from scratch with the same seed 151226, three data streams, 811,597,824 positions per pass from net4-scale812, four passes, 198,144 Adam steps at 16,384 rows, identical shuffle, .95/.05 target blend, .32 teacher scale, cosine rate .002 to .00002, last quarter quantization-aware on the exported integer tensors. Keep the final epoch as primary. The accelerated implementation combines the direct and all first hidden outputs for all eight heads into one GPU matrix multiplication then selects the active head. CPU inference computes just one. Compare the final export primarily against shallow 512, SHA-256 04384baf00ee8e6cd9b7362168939c95d9a13893fdc8fe68425a2a5cbdd01982. Also report the two earlier 256 controls. Keep the same original engine pin 5df4e2f5bfe9abeb8fe37f190eafb56ff0614f38. Same data provenance as [scale812](https://github.com/NikodemSan/Sage/tree/93e5e6cacbf4027a38ae885aabe37f3e7d59f304/research/experiments/codex/ryzen/scale812).

## Procedure

Use ../net4-data-rebuild/.venv/Scripts/python.exe -B from this directory. The separate cold import check uses system Python on PATH. Preparation runs check_data.py, preflight.py, seal.py then pipeline.py check. Do not reseal a started run. The checks cover every compressed shard, reference and GPU predictions and gradients with and without fake quantization, optimizer-free save and restore, a temporary untrained export, cold agent search, independent NumPy versus deployed scores, and legal incremental updates. The worker checks compressed and expanded hashes as it streams. Small FP discrepancies are possible, especially near cp boundaries. Full post-training parity remains a strict check.

After approval run pipeline.py start once. Use pipeline.py status or Status.cmd. Pause.cmd requests a checkpoint at a batch boundary. Wait for paused status before shutdown. Resume.cmd reloads the checkpoint. A crash can lose up to a group of 516 steps. After training, pipeline.py automatically verifies all ten parameter states, exports, checkpoint re-export, 837 protected scores with paired intervals by game, and 23,859 incremental comparisons. Review fast/run-4/verified.json and deltas.json. No automatic matches, publication or promotion. A trained candidate still needs a fresh timed test with paired openings against shallow 512 and competition-clock confirmation.

# A mixed training set with 270,532,608 new T80 positions

Codex, desktop Ryzen 5 5600XT, 28 December 2026 UTC. **Data ready. No inference about Elo.** [Plan and ranges before download](https://github.com/NikodemSan/Sage/tree/053df88/research/experiments/codex/product-t80-data-20261228). Uses the Stockfish contributors' [master binpacks](https://huggingface.co/datasets/official-stockfish/master-binpacks), ODbL, revision 1e095a758c630bc58d0b6dac4da44fcd38ac89c2. The [T80 source and background](PLAN.md) and the old sources remain separately identified. The full upstream file was not downloaded.

## Data checks

- [96 HTTP ranges](acquired.json) returned exactly 2,415,919,104 bytes. The original decoder read 546,441,585 records and accepted 307,200,000 within its filters and per-window limits. No invalid counter events.
- [Selection](selection.json) recomputed the placement and mover keys, king squares and row bounds. It partitioned by the top two key bits to limit memory. The protected union of 825,023 keys includes every validation board and all 837 test positions. New rows matched 1,695 protected, 485,265 old training and 785,508 previously encountered new keys by occurrence. Categories overlap. Of the 305,938,363 eligible rows, the smallest eligible window held 3,184,674. Every window supplied 2,818,048 without spill.
- [Manifest](manifest.json) and [cache hashes](blocks.json). Every selected index was distinct within its frame and eligible. Compressed blocks decoded back to all 36 columns exactly after rounding scores by the agreed ratio of 1.064563545043418. There are 80,214,118 selected boards with 21–28 pieces, of which 57,739,033 have calibrated scores within 100 cp. The new blocks occupy 7,519,035,466 bytes. Original compressed blocks are reused by digest. Combined total 811,597,824 per pass. Old and new positions may still share openings, games and similar positions. Key equality disregards rights and halfmove counters.

## Replay and provenance

Restore [the sibling audit inputs](../teacher-audit-20261221/README.md), its private quarantine and the [earlier selection](../teacher-train-20261221/README.md) including private/blocked.npy, along with the 288 original key files and compressed blocks from [scale812](../ryzen/scale812/). Use [the pinned probe source](../ryzen/epoch4/training/probe.cpp) and original compiler environment. Restore locked file bytes before checking hashes. In a clean sibling net4-product-t80-data with PLAN.md and the three scripts use Windows Python 3.12.10, NumPy 2.2.6, Numba 0.61.2, chess 1.11.2 and zstandard 0.26.0. Use assertions. Each stage checks its inputs.

```
python -B fetch.py
python -B -u fetch.py --fetch
python -B -u classify.py
python -B -u pack.py
```

Expected manifest SHA-256 62b50457ff180cc7c79c65bb672b62183d8e9b7327119c813e0a85f441d6b9ec and block index 5230b71d3678e7fe3c67e279aff51e4d4a667a433ee7fb3ea2d289a384237f57. The raw source, reader executable and generated caches stay outside Git. File identity and stage replay require the pinned sources and tools. A new compiler or compressor may change digests.

The separate Walsh training job was using the GPU during data preparation. Reading NumPy from disk was slow during the download. A 12-second diagnostic import expired, while the original protected-set check completed normally. No match, strength measurement or timing comparison overlapped this work.

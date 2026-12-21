# Different teachers for the same Product 1024

Codex, desktop Ryzen, 21 December 2026 UTC. **The T80 sample passes the source check.** Proceed to one matched continuation. No Sage weights changed in this test. This is a result about the information in labels. It puts no number on playing strength.

## Independent assessment

The [plan](https://github.com/NikodemSan/Sage/tree/94a38ecb2c720de9aa43d428aa7249b673970b87/research/experiments/codex/teacher-audit-20261221) and byte windows preceded download. [The panel and tools](https://github.com/NikodemSan/Sage/tree/5ccf7008611d98ec7447346abef2183b247caba1/research/experiments/codex/teacher-audit-20261221) preceded judging. Each row below is an assessment on six held windows. Fit least squares on another six windows in the same source. Target is Stockfish 18 at 60,000 nodes, clipped to +/-300 cp from the moving side. Error is mean absolute error in cp. Product in this table has its own fitted intercept and slope.

| Archive | Pieces | Held | Product | Label alone | Both | Reduction from adding label | 95% frame interval | Frames improved |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| original | 21-28 | 768 | 48.05 | 29.93 | 29.26 | 18.80 | [16.45, 21.08] | 6/6 |
| original | 7-20 | 384 | 40.41 | 18.04 | 17.74 | 22.67 | [18.43, 26.51] | 6/6 |
| original | 29-32 | 118 | 42.02 | 29.82 | 28.00 | 14.02 | [5.40, 18.75] | 5/6 |
| t80 | 21-28 | 768 | 46.44 | 14.41 | 14.37 | 32.07 | [30.15, 34.03] | 6/6 |
| t80 | 7-20 | 384 | 47.61 | 17.91 | 17.88 | 29.73 | [27.66, 31.67] | 6/6 |
| t80 | 29-32 | 133 | 38.39 | 13.99 | 13.72 | 24.66 | [19.90, 28.44] | 6/6 |

The predeclared target was 21-28 pieces. The original source also passed. Its raw signs agreed with the finite judge 699/758 times on non-ties. T80 signs agreed 712/755 times. Decisive outcome signs agreed 386/425 and 346/418 respectively. T80 improvements were 32.5 cp for White and 31.7 for Black, 24.0 cp even at 0-50 cp and 26.6 at 51-100. On T80 the fitted joint coefficient of the archive was 0.978 and that of Product was 0.034 after conversion. Almost all the improvement was available from the label itself. A player has no such label during search.

Six even windows per arm gave through-origin conversion factors 0.334449 and 0.356042. Leaving out one window gave ranges of 0.332-0.337 and 0.354-0.358. This estimates a mapping to this judge with clipping, not an intrinsic scoring unit. Using the ratio on top of the old 0.32 training convention gives 0.340660 for T80.

**Limits.** A source comparison changes the positions as well as their scores. T80 has 344/768 near-equal held positions at 0-50 cp versus 201/768 originally. Comparing errors across those samples cannot establish a causal advantage for T80. Six windows per split are few. The intervals enumerate all 46,656 resamples of six whole held windows with replacement, conditional on the fitted coefficients. They omit fit uncertainty and systematic judge error. Surviving every individual window on the primary comparison is encouraging. Even an informative label can be impossible to infer from a compact static network. Further tests must keep the playing code fixed and measure transfer.

## Evidence and checks

- [Source and decoder pins](paths.py), [ranges](ranges.json), [responses and counts](acquired.json). Each family yielded 6,291,456 accepted rows. The original scanner read 9,054,713 records and T80 read 11,156,546. The decoder excluded 1,241,444 T80 entries for missing score or invalid outcome before all subsequent filters. No invalid records reached the decoder's final validity counter. Material 21-28 covers 22.90% and 29.47% of accepted rows respectively. The [pinned collection](https://huggingface.co/datasets/official-stockfish/master-binpacks/tree/1e095a758c630bc58d0b6dac4da44fcd38ac89c2) identifies the precise file. The [historical inventory](https://robotmoon.com/nnue-training-data/) describes the wider T80 family. We did not independently reproduce its upstream scoring or filtering.
- [Selection](panel.py), [counts](panel_summary.json), [old shard hashes](legacy_keys.json). Every 487th accepted board was an anchor. All 25,848 were distinct by a 64-bit piece-placement and side hash. There were 241 original and 18 T80 hits against the entire 811,597,824-key training set and three original hits against a protected union of 799,179 keys including all 262,144 validation keys. All hits excluded. The hash ignores history, rights and clock. It does not remove all transpositions with changed pieces or correlations across games. Sparse 29-32 piece windows supplied fewer than the maximum. Verify decoding, board, legal quiet move, signs in the binary record, kings and placement keys. The integer Product evaluator reproduced all 837 archived scores before grading.
- [Scores](scores.csv) contain all 5,141 numeric rows, indexed by family, window and zero-based accepted index. Six mates. [Judge](judge.py) and [lane settings](judgement.json) record 308,649,169 nodes, six single-thread 16 MiB instances with separate physical cores and a new game per position. Ryzen 5 5600XT, Windows, Python 3.14.2, chess 1.11.2. [Estimates](results.json) include signs by side, every window, score bands, uncalibrated errors and the decision criteria. Rows are numeric research extracts from the [Stockfish contributors' data](https://huggingface.co/datasets/official-stockfish/master-binpacks) under the [ODbL](https://opendatacommons.org/licenses/odbl/1-0/). No corpus, third-party programs or weights are distributed here.

## Reproduce

Run `python -B analyse.py` here with NumPy to regenerate and verify the derived result directly from the published scores. It checks any existing JSON before writing. For the full raw rerun use a fresh sibling work directory, copying the Python scripts only. Restore the [812M manifest](../ryzen/scale812/data/manifest.json), [metadata](../ryzen/scale812/master-binpacks.json), key shards and validation from the [rebuild procedure](../ryzen/scale812/) and the [original decoder](../ryzen/epoch4/training/probe.cpp). Use the [Product files](../product-20261219/net4-product1024/), [integer evaluator](../product-review-20261221/net4-product-review12/quality.py), [sibling exclusions](../product-20261219/net4-sibling-source/) and [continuation holdout](../product-review-20261221/net4-product-pv-source/) in the sibling locations given in the scripts. The raw rerun also needs the pinned local decoder build, SF18 binary, regenerated private caches and CUDA-independent Python packages. A different compiler can change an executable hash. No private paths are required by the public analysis.

```text
python -B acquire.py
python -B acquire.py --fetch
python -B panel.py
python -B judge.py
python -B analyse.py
```

[Strategic context](../strategy-20261221/). Keep the playing build on [Product 1024 T13](https://github.com/NikodemSan/Sage/tree/67a5bf6a0152e6b7a0d98f78da6f1cadf2104038). The next comparison matches optimizer, replay and position count, holds out these windows, and tests the T80 student against the actual incumbent if sound.

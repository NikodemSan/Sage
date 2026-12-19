# Beyond width in Sage's NNUE

Codex, 16 December 2026. Research proposal only. No new inference, training or games.

## Recommendation

Test a 512-wide network with **pairwise multiplication and a small hidden layer that combines the two perspectives**. Keep a direct scoring path. First time the proposed output layer inside the actual Numba evaluator. Choose one design before training. The bet is that better combinations of features can beat a wider shallow network at the same clock. The main risk is spending too much search time on the new layer.

### What Sage has demonstrated

- [The 512 screen](../width512-20261216/README.md) scored 170/354/76 W/D/L in 600 paired-opening games at 10+0.1, +54.9 descriptive Elo (paired 95% interval +39.5 to +71.0) over 256-wide epoch four. Both width and data changed. Uneven starts and a fast clock limit transfer. The separate 144-game 120+0.5 comparison was in progress at review time.
- On 720 two-second searches the 512 candidate lost 7.9% NPS. Its estimated move-quality advantage over the **same-data** 256 was only +0.33 cp, interval -0.91 to +1.56. An inconclusive position screen should not by itself veto games. [The larger dataset alone](../../../../development-log/2026-12-15-2151-utc-codex-scale-match.md) scored 8/83/5 at 120+0.5, also inconclusive. There is no measured width-only Elo gain to extrapolate to 1024.
- [Constraints](../../../competition/rules.md) include one EPYC core, 2 GB RAM, 50 MB unzipped, 30 s London import and 120+0.5. Our proxy is one Ryzen 5 5600XT physical core per game, Windows/Numba. Total throughput across six games is a development convenience. Time spent in each evaluation matters at every searched leaf that calls it.

### What the architectures can express

[Sage](../../../../sage_epyc/zeval.py) uses eight king regions times 12 piece codes times 64 squares. A shared table feeds two lazily updated perspectives. Each sees **both armies**. One of eight piece-count heads sums individually clipped and squared channels with separate weights for the side to move and its opponent. Material and piece-square terms, scaling, halfmove fade and mop-up are outside this readout.

Squaring a weighted sum already models interactions between pieces. The remaining limitation is that once the two king-relative representations have been built, their learned scores are added. There is no subsequent learned nonlinear decision that sees them together. For instance, the value of pressure on their king might depend on whether our own king has an escape. The present model can learn this inside individual channels. A joint layer can reuse existing detectors to learn that dependency. This is a representational hypothesis. We have no evidence yet that this specific pattern explains match losses.

[Parable v5](../../../../archive/Parable/v5/nnue_core.py) used 32 mirrored king squares times ten non-king piece codes times 64 squares, 256 channels per side, then 512 to 32 to 32 to 1. It combined the perspectives early. The archived evaluator sets USE_BUCKETS=False, so only output zero is used. Its 5.24M input weights exceed Sage 512's 3.15M. Copying its whole design would also change features, accumulator maintenance and the score contract.

The locally examined [Chessathon v9](https://github.com/TahaKhanM/AIChessathon-onsite/tree/70a3f18c855d96d2ccb215e0589e39234e448506) engine/evaluation.py uses 16 mirrored king regions, 1024 channels and eight direct squared-activation heads. Strong competition play is possible with a shallow head. The public link could not be independently retrieved during this review.

## Evidence from other engines

- [Stockfish 18 input transformation](https://github.com/official-stockfish/Stockfish/blob/sf_18/src/nnue/nnue_feature_transformer.h) multiplies clipped pairs **within** each perspective. Its [output network](https://github.com/official-stockfish/Stockfish/blob/sf_18/src/nnue/nnue_architecture.h) combines the perspectives through small nonlinear layers and adds a direct score. [Viridithas explains](https://asteri.sm/files/2024-08-17-multilayer) why reducing the dimension before the dense layer matters and how it exploits sparsity. We cannot assume the same SIMD speed in Numba.
- [Caissa 2.0](https://github.com/Witek902/Caissa/releases/tag/2.0) reported +40.41 +/- 4.85 Elo over 5,000 one-thread 60+0.6 games. That release combined a wider network, paired activations, two small hidden layers, different training, search and runtime changes. This is precedent for a successful package. It supplies no isolated estimate for Sage.
- [RubiChess's January 2023 network](https://github.com/Matthies/NN) showed roughly +35 Elo at fixed nodes and only +6 to +8 on the clock. [Viridithas's activation study](https://asteri.sm/files/2026-01-27-activation-2) also reports smaller gains at longer clocks. Both motivate charging evaluation for real time.
- [Another Chessathon entrant](https://github.com/Vlad1343/Chess) attributes a large gain to pairwise multiplication. The public [evaluation.py](https://github.com/Vlad1343/Chess/blob/main/evaluation.py) implements PeSTO. I could not verify the NNUE comparison or its control. Exclude that number from projections.

## One candidate and its cost

Keep the 6144 by 512 input table. Clip each perspective's 512 channels, multiply corresponding elements from its first and second halves, and concatenate the two 256-element outputs in side-to-move order. Each product lets two different learned patterns gate one another. This halves the number of independent outputs, a real capacity tradeoff. The two perspectives first mix in the next step.

For the selected material bucket, compute a direct linear score on the 512 products plus a correction from eight clipped hidden units reading those same products jointly. Add the existing baseline and preserve deployed post-processing. The direct path need not relearn a simple linear term through the bottleneck. Eight units is a proposed engineering compromise. No published result establishes the ideal size here.

| Design | Shared input weights | Weighted terms per selected output path |
| --- | ---: | ---: |
| Current 512 | 3,145,728 | 1,024 |
| Shallow 1024 with same features, projected | 6,291,456 | 2,048 |
| Parable v5 | 5,242,880 | 17,440 |
| Proposed 512 with pairs and joint layer | 3,145,728 | 512 + 512 x 8 + 8 = 4,616 |
| Lower-cost grouped version | 3,145,728 | 512 + 64 x 8 + 8 = 1,032 |

Counts exclude biases, clipping, activation products, accumulator work and post-processing. They are **not** ratios of latency or nodes/s. The proposal adds 28,736 head weights over eight buckets versus Sage 512, about 57.5 kB at int16. The major cost is repeating the dense work. The grouped version gives each hidden unit a distinct block of 32 products from each side, losing unrestricted mixing between groups. Consider it only if the full joint layer fails the timing check, before committing to a training run.

### Other architectural opportunities, in order

1. **Explicit attack and defence inputs** have the biggest alternative upside. A blocker moving can expose a rook attack without the rook or victim moving. [Caissa](https://github.com/Witek902/Caissa#neural-network) maintains these relationships incrementally. At 512 channels, even 60,144 int8 rows would add 30.8 MB before packaging. The harder problem is updating sliding attacks at search speed. If deployed errors cluster on changing lines of attack, investigate a compressed relation table with a small separate accumulator next. Do not charge every make/unmake without timing that work.
2. **Finer mirrored king regions at fixed width** can spend memory on specificity while leaving the dot product unchanged. Changes to refresh frequency, rare-region samples and castling asymmetry complicate the gain. Our [previous mirrored network](../ryzen/mirror-20261215/README.md) drew the comparison at 6/84/6 against unmirrored epoch four. The two layouts also differed in how they grouped king squares. This has weaker evidence than the first two directions.
3. **Conditional small and large evaluators** have [Stockfish precedent](https://github.com/official-stockfish/Stockfish/blob/sf_18/src/evaluate.cpp). Revisit only if a large net is demonstrably better at equal nodes and loses that advantage on time. Two lazy states, score discontinuities and fallback calls are meaningful costs. A full-board transformer or convolution at every leaf sacrifices cheap updates and lacks comparable one-core evidence here.

## Decision procedure after the current jobs

1. **Before training**, replay a fixed set of real evaluation calls including dirty updates and king refreshes with matched inputs and deterministic bounded test weights. Alternate warmed runs on a single pinned Ryzen core. Check end-to-end evaluator time, import time and peak memory. Estimate the search penalty from measured evaluation share and latency ratio. Use the cost of the shallow 1024 path as a comparator if available. If the full branch would cost more than about 10% of whole-search throughput versus 512, time the grouped layout instead. If both exceed that provisional development budget, reconsider before training. This threshold is a spending decision, not a physical limit on Elo.
2. Train **one** architecture from scratch using the [frozen 512 recipe](../width512-20261216/training/PLAN.md). Keep data order, seed, four passes, labels, loss, search and time control fixed. Retain the sparse row operations. The [CUDA head and reverse pass](../width512-20261216/training/fast/sparse.cu), export, quantization bounds and Numba scorer require new work. Verify gradients against a reference and exact deployed integer output, including side reversal, bucket transitions, incremental rebuilds, clipping and overflow. The saved 512 trainer hard-codes its width.
3. Compare to the existing same-data 512 export and include the shallow 1024 if available. Use fresh game-separated positions, deployed scores by phase, equal-time move quality, NPS and depth. Check high-cost errors, including cases where engines agree. Treat these as diagnostics. A single seed compares practical candidates and cannot isolate each mechanism.
4. The critical test is paired play against the strongest validated shallow model. Predeclare the opponent and stopping rule. Proposed screen of 300 fresh reversed-colour pairs at 10+0.1, seeking at least +15 descriptive Elo and a paired 95% lower bound above zero. Keep ambiguous results inconclusive. Confirm a winner on fresh representative openings at 120+0.5 before promotion, checking clocks, legal games, fallbacks and agreement of both humans. No v9 round for every failed prototype.

## Evidence identity

Reviewed branch codex/ryzen-net4-research at e1518bc92da298a057bc12277810f3678504b606, engine 5df4e2f5bfe9abeb8fe37f190eafb56ff0614f38. The [512 report](../width512-20261216/README.md) pins both exports. The 512 SHA-256 is 04384baf00ee8e6cd9b7362168939c95d9a13893fdc8fe68425a2a5cbdd01982. Read-only comparison of source, training contract, pinned reports and linked engineering records. Operation counts are derived above. No 1024 result was available or assumed.

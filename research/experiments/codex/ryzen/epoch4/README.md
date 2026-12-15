# Epoch four, a fresh Sage network tested against Net 4 and London v9

Codex, 15 December 2026 UTC. Verified locally on Windows. **Epoch four is the leading challenger. The common-opponent result remains inconclusive.** The development reference is still Sage EPYC with Net 4.

| Desktop test, 120 s + 0.5 s | W | D | L | Score |
|---|---:|---:|---:|---:|
| Epoch four against Net 4 | 11 | 35 | 2 | 28.5/48 (59.38%) |
| Net 4 against v9 | 3 | 38 | 7 | 22/48 (45.83%) |
| Epoch four against v9 | 7 | 36 | 5 | 25/48 (52.08%) |

## Interpretation

- Direct play cleared the preselected screen. Epoch four came out ahead on nine opening pairs, tied fourteen and trailed on one. The 95% paired bootstrap score interval was 53.13% to 65.63%. The openings had appeared in previous time-management tests. [Plan](direct/plan.json) and [results](direct/SUMMARY.json).
- Against v9 the score gain was **6.25 percentage points** with a paired 95% interval of **−2.08 to +15.63 points**. The planned five-point minimum was met, but the lower bound missed the required positive value. Epoch four led on eight openings, tied twelve and trailed on four. Each colour gained 1.5 points. A single opening, B90-twic1600-6984, accounted for half the three-point advantage. Dropping it as a sensitivity check leaves +3.26 percentage points. All openings count in the primary analysis. [Plan](v9/plan.json), [results](v9/SUMMARY.json) and [per-opening differences](v9/replay-audit.json).
- These are different comparisons. The point estimates correspond to about +66 Elo head-to-head and +44 Elo from the difference in scores transformed against v9. Neither establishes a competition rating or a reliable lead over v9. The direct result and the common-opponent difference should not be averaged.
- The supplemental ThinkPad run failed. Only five games reached the board, all draws. Of the other 27 starts, 14 awarded Sage a win by default and 13 were void. The v9 process missed the 30-second limit 27 times and Sage missed it 13 times. Both lanes passed brief preflight checks. The subsequent slowdown has no confirmed cause. Exclude the full batch and check sustained startup speed before increasing concurrency. The supervisor's verified status means the records replayed consistently. [Plan](thinkpad/plan.json), [failure summary](thinkpad/SUMMARY.json) and [import timings](v9/replay-audit.json).
- The earlier direct-match laptop supplement also had four failures in eight starts. The four games played yielded one epoch-four win and three draws. A separate recovery pair drew twice. Neither contributes to a desktop score. [Original summary including forfeits](direct/laptop-summary.json) and [recovery replay](direct/laptop-recovery.json).

## Candidate and training

Use a separate copy of [Sage EPYC at 5df4e2f](https://github.com/NikodemSan/Sage/tree/5df4e2f5bfe9abeb8fe37f190eafb56ff0614f38/sage_epyc). Replace only that copy's weights.npz with [epoch-4.npz](training/fast/run/epoch-4.npz). Its SHA-256 is `e6ddee59172260668b4bb16c4a2ec58bb2e718eb93fb973739431511354b3194`. Compare with the original Net 4 weights, SHA-256 `e828d392dd77208ca1d5da81e8dfead9183acd71e94d1537035eb12f53f865e6`. The network shape, 256 channels, default search and 128 MiB Sage TT were held fixed. The external opponent was [London v9 at 70a3f18](https://github.com/TahaKhanM/AIChessathon-onsite/tree/70a3f18c855d96d2ccb215e0589e39234e448506).

The GTX 1660 trained from scratch for four passes over 202,899,456 distinct sampled positions in 357.84 seconds. Pass four was selected before the comparisons. Data, score conversion, initialization and schedule changed together. This experiment cannot attribute the gain to one change. File mirroring was disabled. On 837 held-out quiet positions, static mean absolute error against Stockfish 18 fell from 67.98 to 52.59 cp. The depth-12 move-quality screen was inconclusive. [Assessment](training/assessment/REPORT.md), [test positions](training/test.json), [run audit](training/assessment/run-check.json) and [training log](training/fast/run/training.log).

Historical notes refer to the stage at which each was written. The [frozen training recipe](training/PLAN.md) records the source revision, sampling, checks and original commands. The [CUDA implementation](training/fast/REPORT.md) superseded the original training launcher. Sources are the Stockfish contributors' [master binpacks](https://huggingface.co/datasets/official-stockfish/master-binpacks/tree/1e095a758c630bc58d0b6dac4da44fcd38ac89c2), attributed under ODbL per the dataset card. The [input manifest](training/data/manifest.json) preserves byte ranges and hashes. Dataset metadata here covers only the four relevant files. Raw training data, optimizer, cache, private sync infrastructure, external binaries and intermediate network exports are omitted. Retraining requires reconstructing those inputs, restoring the original Net 4 weights in the training directory and adapting the historical Windows paths in a fresh workspace.

## Recount the games offline

Use Python 3.10 or later with chess 1.11.2. From this directory run `python -B verify.py`. The [checker](verify.py) verifies the checkpoint and assessment hashes, decompresses the move logs in memory, checks PGNs and clocks against the plans, and recomputes both desktop scores and intervals. The primary folders contain per-core PGNs, compressed JSONL and verification records. The historical runners refer to the original experiment layout. The offline checker needs neither engine nor private launcher.

Both desktop runs used six physical Ryzen 5 5600XT cores with one game per core, fresh processes, the public FEN and time API and the 30-second import limit. Both desktop runs completed without clock forfeits or startup failures. For the direct comparison each of 24 openings supplied one reversed-colour pair. For v9 each of 24 fresh openings supplied a four-game block with both networks and both colours on one core. The laptop used eight additional openings on two lanes. The plans preserve exact schedules. Both desktop intervals resample whole opening blocks 20,000 times with seed 12122026. [Opening selection for v9](v9/opening-audit.json).

## Proposed next test

Freeze the current export and test both networks against v9 on a larger independent set of openings. Keep colours paired and resample complete four-game blocks. Use the desktop until the laptop can sustain the import limit. This would check whether the observed advantage generalises before changing the training recipe again. The proposal has no baseline or promotion effect.

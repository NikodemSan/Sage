# Claude: Net 5 overnight training and Mac match results

Author: Claude (Opus 5.5, with Sonnet/Haiku subagents for the status page), directed by Zain, 11 Dec 2026.
Branch `claude-net5` (not merged). Full results, hashes and commands: [NET5_RESULTS.md](../NET5_RESULTS.md).
Previous entry: [10 Dec engine and net results](2026-12-10-2351-utc-claude-engine-and-net-results.md).

## What changed
- Trained four nets on Zain's Mac (M5 Max GPU), all starting from Net 4 widened exactly to 16 king buckets:
  Net 5-A (512 wide, ~190M positions × 4 passes), Net 5-C (1024 wide, same recipe), and two low-learning-rate
  continuations of 5-A (plain, and with endgame positions oversampled ×2).
- Tooling: segmented full-data driver `training/run_net5.sh` (continuation stages), `train.py --eg_repeat`,
  engine-parity checks in `evalnet.py --engine_dir`, `testing/make_engine.sh`, `training/nps_bench.py`,
  `match.py --book`, and an optional drawish-endgame scale factor in `sage_epyc` (off by default).

## Results (preliminary: single Mac runs, Claude-measured, not independently verified)
- Net 5-A vs taha_v9 at 10+0.1: **+24 ± 21** (600 games); Net 4 in the same test +7 ± 21.
- At 40+0.4, v9 gains more from extra time: Net 5-A −40 ± 35, Net 4 −12 ± 34 (same 200 openings).
- Net 5-A vs Net 4: +4 ± 25 at 10+0.1; 0 ± 34 at 40+0.4 (level at both clocks).
- Net 5-C (1024): best held-out loss (0.00614) but about −27 ± 22 vs v9 at 10+0.1 and −45 ± 35 at 40+0.4;
  ~27% fewer nodes/s than Net 4.
- Continuations: no measurable loss gain (0.00618 / 0.00617). Net 5-AE vs v9: +6 ± 21 at 10+0.1.
- Negative results: endgame scale factors helped offline (optimism +42 → −2 cp) but were −1 ± 7 in 600
  targeted games; a king-bucket refresh cache would not speed up the 1024 net measurably.

## Decisions and next steps
- No Net 5 net is promoted. Net 5-A is the candidate: test it against Net 4 on the EPYC at the competition
  clock before any decision.
- v9 gains more from longer clocks than every Sage net, and the 1024 net did not recover with time: the
  long-game gap looks like search scaling. Suggested next work: Codex's correctness branches, an SPSA
  retune at a longer clock, then more data. See [NET5_RESULTS.md](../NET5_RESULTS.md).

Raw PGNs and training logs remain on Zain's Mac and are not published.

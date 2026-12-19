# Sage strength strategy and clock review

Codex, 14 December 2026 UTC. Retrospective analysis only. No new games, searches or candidate. Shared pin unchanged.

## Finding

The [published archive](https://github.com/NikodemSan/Sage/tree/91fd2620f870994cfa543e244f9743b67f9501a7/research/experiments/codex/ryzen) includes two external-opponent screens. Restricting each to the unchanged Sage EPYC 5df4e2f, Net 4 e828d392dd77208ca1d5da81e8dfead9183acd71e94d1537035eb12f53f865e6 against London v9 70a3f18c855d96d2ccb215e0589e39234e448506 gives 96 games, 48 distinct paired starts. The pin scored 45.31% with an opening bootstrap interval of 40.10% to 50.52%. The games do not establish a precise deficit. The 37 versus 22 sustained leads at move 40 in the earlier phase review cover all 192 games across three related Sage builds. Those leads are a descriptive signal from the players' scores.

Average cumulative wall seconds per side in the 32 pairs where both games reached 40 turns each, at 120+0.5 on Ryzen. Turn numbers count decisions from the supplied position. All intervals here are descriptive, two-sided 95% percentiles resampling opening pairs 20,000 times with seed 123.

| Own turns | Pin | v9 | v9 minus pin | Interval | Pairs v9 spent more |
| --- | ---: | ---: | ---: | ---: | ---: |
| 10 | 24.20 | 31.06 | 6.86 | 5.60 to 8.26 | 32 |
| 20 | 49.42 | 56.93 | 7.52 | 5.66 to 9.35 | 29 |
| 30 | 75.65 | 78.67 | 3.02 | 0.45 to 5.52 | 26 |
| 40 | 97.29 | 95.36 | -1.93 | -4.69 to 0.68 | 16 |

Conditioning on duration selects survivors. Across all 48 pairs v9 used 6.32 more seconds through ten turns (5.26 to 7.42), positive in 46. For the very first move at the identical FEN with colours reversed, v9 used 1.45 more seconds (1.04 to 1.88), positive in 38. The engines chose different moves 13 times. Subsequent positions can differ. These are differences between complete systems. The clock effect on decisions and games is unknown.

## Decisions to test

1. Lowest-cost intervention. Redistribute roughly six seconds into the first ten decisions, funded by lower later targets and a taper back to the reference schedule. Keep stop protections, root stability logic, history, engine, openings and time control fixed. Use actual observed wall time to check the intended redistribution. Include games ending early, flag risk, deteriorations and all later decisions. Compare costs through turn 40 in long games as a secondary check only. Coordinate with Claude's planned clock work. A timing difference could reflect iteration costs or evaluation scale. This is an experiment, never an instruction to imitate v9's constants.
2. Highest upside architectural experiment. Compare a compact interaction-based NNUE against a matched conventional retrain and actual Net 4. Keep 256 channels, eight buckets and identical residual baseline, labels, data partitions and tuning budget. Try products of distinct activated channels versus the current squares. Halving the number of terms could lose representational capacity. Check integer parity, real throughput and move rankings on previously unseen sibling positions and quiet leaves from ordinary searches. Account for both errors corrected and introduced. Follow with equal-time games. Only then consider separate experiments with file-mirrored king features or mixed sibling-ranking and value supervision. No training shards were present in the local checkout. Do not assume access to private checkpoints.
3. Retain the pawn-key and occupancy challenger for comparison. Validate useful changes individually and then together. Neither a full rewrite nor more isolated TT repairs are justified. The earlier private recheck used 9.1% more nodes on selected cases. Recovering local cutoffs changed 42 moves in the selectivity audit, four better and 14 worse by the grading proxy. These are specific negative results.

## Strength measurement

Freeze fresh near-level openings grouped by family and a small independent opponent suite. Use direct paired self-play for sensitivity, external opponents for transfer. Keep the public interface, six physical Ryzen lanes with one core per game, default options, 120+0.5, cold import and memory gates, and record the full clocks. The 36-pair direct speed pilot had standard deviation 0.13063 in the pair-mean score. At this variance an approximate fixed two-sided 5% test with 80% power for a 20 Elo alternative needs 163 pairs, versus 648 for 10 Elo. Formula in review.py. The pilot is small, exceptionally drawish and may underestimate the variance of a different change. Re-estimate from a separate pilot before locking the confirmation size. Set a practical effect target and stopping rule before looking. A positive lower bound would support a gain, without proving a gain of the full target size. Separate discovery and confirmation.

## Reproduction and sources

With Python 3.14 and NumPy 2.4.3, run python -B review.py PATH_TO_RYZEN where the argument is the ryzen folder at the archive commit above. Compare with results.json. The script verifies 18 lane event-log hashes against their summaries and asserts pairing, board identity at the first decision and aggregate direct score. Earlier training notes are in [Claude's report](https://github.com/NikodemSan/Sage/blob/306d3fe/research/experiments/claude/REPORT.md) and [Net 5](https://github.com/NikodemSan/Sage/blob/1718bd3/NET5_RESULTS.md). The latter's private logs were unavailable. The [rules](https://github.com/NikodemSan/Sage/blob/306d3fe/research/competition/rules.md) require original implementation and self-trained weights. The [Sage code](https://github.com/NikodemSan/Sage/tree/5df4e2f/sage_epyc) and local v9 source at the commit above were inspected. [Another London finalist](https://github.com/Vlad1343/Chess) reports a gain from pairwise multiplication. [Stockfish's feature transformer](https://github.com/official-stockfish/Stockfish/blob/master/src/nnue/nnue_feature_transformer.h) also uses paired products. Neither comparison estimates the gain for Sage.

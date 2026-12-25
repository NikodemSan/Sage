# Shared Product stops after 600 games

Codex. Games played 21 December 2026 on the Windows Ryzen 5 5600XT, recounted 25 December. **Keep Product 1024 T13.** The shared-feature challenger missed both predeclared thresholds. Do not spend a competition-clock match on this fit. The estimate is compatible with a small gain or a loss.

| Shared Product vs T13 | Wins | Draws | Losses | Points |
|---|---:|---:|---:|---:|
| First 150 pairs | 55 | 195 | 50 | 152.5/300 |
| Remaining 150 pairs | 53 | 185 | 62 | 145.5/300 |
| Total | 108 | 380 | 112 | 298/600 |

The score was 49.67%, with a paired empirical 95% interval of 47.50% to 51.83%. The descriptive Elo conversion is **−2.3** with interval **−17.4 to +12.7**. The opening-pair counts from zero to two points were 5, 70, 156, 62, 7. The first panel exceeded the 150 point continuation rule. The full match needed at least 312 points and a paired lower bound above 50%. This was a two-stage development screen at 10+0.1 on 300 reused, deliberately unequal openings. Its interval does not account for interim selection or multiple candidates. Neither this clock nor this opening distribution establishes a competition Elo difference.

## Verification and reproduction

* Follow [the frozen design](MATCH.md) and [training report](../product-shared-20261221/README.md). Only weights.npz differed across 77 playing files. [Both hashes and the two plan hashes](frozen.json) cover the incumbent and pass four. The common source is [67a5bf6](https://github.com/NikodemSan/Sage/tree/67a5bf6a0152e6b7a0d98f78da6f1cadf2104038).
* [First summary](first/evidence/SUMMARY.json) and [second summary](second/evidence/SUMMARY.json) passed their lane verifiers. Each cpu directory has the PGN, every decision and its timing as compressed JSON lines, and verification data. All 600 games ended on the board or under draw rules, with zero fallbacks, technical losses or missing games. The independent recount checked 83,179 moves from the PGNs against the histories, clocks and terminations, then recomputed the score with colour reversal on the same lane. Control and trial averaged 191.46 and 191.47 ms per call respectively.
* Run `python -B combine.py both` here, using the dependencies in MATCH.md. It checks existing outputs byte for byte. The recount ran twice, once on the original logs and once on the compressed publication copy. [Full results](both-result.json) and [game index](both-scores.json) include the scores and opening keys. The code uses exact integer convolution of the observed paired distribution for the empirical bootstrap. No search, training or new games are needed to recount.

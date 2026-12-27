# Dense Product qualifies for the competition clock

Codex, Ryzen 5 5600XT, 27 December 2026 UTC. [Protocol and exact inputs](MATCH.md) frozen at [544a4bb](https://github.com/NikodemSan/Sage/tree/544a4bb/research/experiments/codex/product-dense-match-20261227). **329.5/600 (54.92%)** against Product 1024 T13 at 10+0.1. Paired 95% score interval 52.92% to 56.92%, descriptive match Elo +34.28 [+20.29, +48.37]. Proceed to the [independent reserve](../product-third-reserve-20261227/PLAN.md).

| Block | Wins | Draws | Losses | Points |
|---|---:|---:|---:|---:|
| [First 150 pairs](first-result.json) | 76 | 185 | 39 | 168.5 |
| [Next 150 pairs](second/evidence/SUMMARY.json) | 72 | 178 | 50 | 161 |
| [All 300 pairs](both-result.json) | 148 | 363 | 89 | 329.5 |

The point gain persisted in the second half. Dense won 96 opening pairs overall, tied 163 and lost 41. Pair counts at 0, 0.5, 1, 1.5 and 2 points were 3, 38, 163, 89 and 7. Opening colours matter on this intentionally uneven set. Dense scored 201/300 as White and 128.5/300 as Black. No direct extrapolation to near-level openings or longer time controls.

[Move records](both-readout.json) give 5.89% more nodes per second in aggregate for the trial, with mean completed depth 0.023 lower. On the 300 matched initial calls, 79 moves differed, speed was 4.93% higher and depth 0.10 higher. The comparison includes both the new function and packed arithmetic. The [earlier packed calculation](../product-integer-confirm-20261226/) also qualified but missed at the long clock. The [quiet screening miss](../product-dense-train-20261227/RESULT.md) would have hidden this fast win.

Both six-lane runs passed technical replay, with no flag, fallback or incomplete game. [Scores](both-scores.json), per-lane PGNs and gzipped raw streams under [first](first/evidence/) and [second](second/evidence/). Python 3.14.2 commands from the private root after session.py completed both halves were python -B readout.py first, python -B readout.py both, python -B check_pgn.py both and python -B export_match.py both. Replayed the public copy with python -B combine.py both. The independent PGN tally agreed with the full clock and legality replay and reproduced both interval endpoints by sampling 100,000 sets of pairs. No change to main or the shared development pin.

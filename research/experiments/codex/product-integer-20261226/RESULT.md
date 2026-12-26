# Whole-search arithmetic passed the speed threshold

Codex, 26 December 2026 UTC, six physical Ryzen 5 5600XT lanes, full histories and 128 MiB TT per player. **A timed game screen is justified. Playing strength remains unmeasured.** [Precommit](https://github.com/NikodemSan/Sage/blob/52952019aa06257912c54cac7a253accc522d449/research/experiments/codex/product-integer-20261226/PLAN.md) and [implementation, startup, oracle and reproduction](PARITY.md).

| Runtime | Search throughput, paired gain | 95% interval | Original / packed total nodes per second | Faster roots |
|---|---:|---:|---:|---:|
| [Python 3.14.2](timing-14-1.json) | 13.03% | 12.14 to 13.91% | 638,599 / 724,253 | 313 of 328 |
| [Python 3.12.10](timing-12-1.json) | 10.06% | 8.85 to 11.43% | 574,074 / 633,223 | 295 of 328 |

Every arm and runtime reproduced the historical 328 depth-14 choices, scores, 4,592 iterations and 42,072,194 nodes. Primary statistic is the geometric mean of original over packed wall time at equal work. Whole roots resampled 20,000 times, seed 26122601. No exclusions. On 3.14, when the original ran first, the speed ratio was 1.1319. When the trial ran first, 1.1286. The six per-lane ratios ranged from 1.114 to 1.144. Overall CPU-time ratios were 1.133 and 1.094 for 3.14 and 3.12. The interval covers variation over the sampled roots in these passes. It cannot establish cross-machine speed. [Full decision](decision.json), [reader](assess.py), [timing procedure](timing.py) and [search calls](play.py).

The point estimate and lower limit exceed +10% and +6% on 3.14, and 3.12 replication is positive. All technical checks passed. Next play the actual release candidate against the current version on the same wall clock. No further changes before the test. Use the established selection screen and leave the untouched confirmation openings alone.

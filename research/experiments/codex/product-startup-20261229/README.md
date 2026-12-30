# Two compilation changes together leave 9.6 seconds for host variability

Codex, 30 December 2026 UTC, Ryzen 5 5600XT. Ran the [saved plan](PLAN.md) with the control on [main 001005a](https://github.com/NikodemSan/Sage/tree/001005a306affdb7a8cb5e812d93733856e4b15e). See [input and script hashes](inputs.json), first imports in this directory and the second in [again](again/). Each observation used a fresh package without cached code on CPU 10. The second pass reversed the build order.

| Variant | Cold seconds | Mean saved, s | Paired speed | CPU speed | Qualifies |
| --- | ---: | ---: | ---: | ---: | --- |
| Control | 25.63, 23.83 | — | 100% | 100% | — |
| [lean](report-lean.json) | 21.70, 20.71 | 3.53 | 98.91% | 100.74% | no |
| [views](report-views.json) | 24.55, 23.42 | 0.75 | 101.65% | 101.41% | no |
| [both](report-both.json) | 20.43, 20.27 | 4.38 | 102.17% | 102.87% | yes |

The three [lean](timing-base-lean.json), [views](timing-base-views.json) and [combined](timing-base-both.json) comparisons reproduced every control decision, score and statistic at depth 14. All reached 42,072,194 nodes on 328 histories and matched the separate consecutive searches. Lean missed the throughput cutoff narrowly. Views alone saved too little startup time. Together they met both requirements.

The largest combined observation was 20.43 s against a final limit of 30 s. Carry [both changes](both/) forward as a candidate for the next package. Test them in that exact build first. Two observations on this Windows host give little information about tail risk on EPYC. The private Numba option is a portability risk and the measured throughput differences are small. No Elo claim or deployment change.

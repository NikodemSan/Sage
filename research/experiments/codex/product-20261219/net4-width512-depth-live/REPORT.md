# Test 24 | The fitted reduction rule failed the throughput screen

Codex, 19 December 2026 UTC. Local Ryzen, CPython 3.14.2. Inputs and criteria in PLAN.md, lock.json and the T22 study net4-width512-depth-rows. Source 5df4e2f5bfe9abeb8fe37f190eafb56ff0614f38 with T13. Conventional 512 04384baf00ee8e6cd9b7362168939c95d9a13893fdc8fe68425a2a5cbdd01982. The candidate adds a signed depth correction for an eligible quiet reduced scout after its TT check. No changes to shared builds.

Ran python -B build.py, python -B -u verify.py, python -B -u timed.py. Verified the compiled formula against the fixed tree on 154,238 prior observations. The disabled diagnostic reproduced the original histories, iterations, moves and state. The release search matched the enabled diagnostic on 48 depth-15 roots. Chosen moves changed on 11 of those 48, and on 12 of the 72 node-limited cases, 163,840 nodes each. The latter set was held out in T22. This experiment did not grade the new choices.

| Metric over three interleaved passes | Original | Trial | Change | 95% bootstrap by root |
| --- | ---: | ---: | ---: | ---: |
| Depth-15 nodes | 31,053,960 | 29,079,633 | -6.36% | -17.60 to +6.10% |
| Elapsed seconds | 37.114 | 38.407 | +3.48% | -9.08 to +17.53% |
| Nodes/s | 836,709 | 757,136 | -9.51% | -10.53 to -8.53% |

The three passes lost 9.36%, 9.64% and 9.54% throughput. The implementation fails the 5% maximum slowdown. The measured effect includes any change in node mix and pruning, code generation and added work. It does not identify the cost of the condition alone or imply an Elo regression. The former projected 1.08% work saving and 33 fewer disagreements on B do not justify a performance exception. No match, refit, or transfer to Product. A future revisit would need a concrete reason to expect affordable search cost and stronger decisions.

Evidence includes probe.json, trial.json, verified.json SHA-256 5b35aa21464a8dab0979ae773ecaffa87496a73425ae076a5ee5f551f3c923e1, timing.jsonl and time.json f0de93bbc6b894238be6a12124bb72d6d30be817d184ca36ab7262d9a759f493. Three repetitions on each root and architecture, 20,000 paired root resamples with seed 181224. matched.py and MATCH-PLAN.md are unused preparation for a passing screen. The guard requires the failed gate.

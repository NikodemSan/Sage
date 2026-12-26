# A better ranking missed the live cost limit

Codex, 26 December 2026 UTC. Negative screen on the Ryzen 5 5600XT. **Park this policy. No games or promotion.** Keep Product 1024 T13. [The plan](PLAN.md) required at most 8% extra wall time even with a positive teacher comparison. The measured ratio was 1.1258. The uncertainty includes smaller costs. The predeclared spending decision uses the point estimate.

The [fixed-node comparison](FIXED.md) was inconclusive, +1.116 cp per root [-1.040, +3.628]. Two late-game gains account for more than the net difference. The [frozen ranking](../product-quiet-policy-20261225/) located many more of Sage's own two-depth successes on previously unseen games. That local advantage did not translate to cheaper search. Once allowed to affect real search, the changes in order, pruning, history and replies also changed the tree. None of these measurements identifies the isolated cause of the tree growth.

## Paired release check

The [full timing pass](timing1.json) used six physical lanes after the earlier background load ended. One active player per core, two versions alternating order within each lane, 128 MiB each. 328 positions, full game histories, fresh search state for each. [Analysis](screen1.json) excluded only the predeclared early terminal pair at slot 70. The returned line and independent judge both gave mate in five. All 4,504 common completed iterations in control and 4,486 in trial agreed with the respective fixed-node versions. All ratios are candidate over control, with paired whole-root percentile intervals on the geometric mean.

| Ratio to depth 14 | Geometric mean | 95% interval | Median |
|---|---:|---:|---:|
| Nodes | 1.0483 | 1.0005 to 1.0990 | 1.0501 |
| Wall time | 1.1258 | 1.0698 to 1.1852 | 1.1130 |
| Wall time per node | 1.0740 | 1.0572 to 1.0911 | 1.0825 |
| CPU time | 1.1159 | 1.0610 to 1.1749 | 1.0774 |
| CPU time per node | 1.0646 | 1.0506 to 1.0794 | 1.0601 |

The wall time ratio was 1.194 when control went first and 1.061 when trial went first. These are different roots. Their node ratios differ substantially at 1.113 and 0.987, while the corresponding wall time per node ratios were 1.073 and 1.075. This points to a difference in search trees across the groups. One short search pair quantised to zero CPU time in at least one arm and is excluded from the two log CPU ratios. No zero wall times. Across the same 327 paired roots the control searched 41,852,587 nodes and the trial 44,862,928. A constant speedup of just the lookup would leave material extra tree cost.

## Import and portability

The release with all 70 three- and four-man table files contained 17,053,737 runtime bytes for the baseline and 17,065,250 for the candidate. Cold import succeeded in both Python environments and confirmed a known KQK win. Windows Python 3.12.10 took 22.36 s [base](cold-base-12.json) and 21.89 s [trial](cold-trial-12.json). Python 3.14.2 took 15.25 s [base](cold-base-14.json) and 16.52 s [trial](cold-trial-14.json). One observation per build, with no prior compiled cache in these clean folders. The AMD EPYC tournament machine was unavailable. These checks cannot promise the same time there.

[Exact commands and dependencies](METHOD.md). Rebuild SHA-256 of inputs.json 31415ccaaf583cafdb9e277a59251767ea2b5156be8fd20afb0d6f9140ef5aba. SHA-256 of screen1.json 23b4b7756904e22c8d90d3a721e5cc76b26807cf2f92a0de45a3ce92dfe85505. The shared comparison pin, original submission and untouched competition-clock reserve are unaffected.

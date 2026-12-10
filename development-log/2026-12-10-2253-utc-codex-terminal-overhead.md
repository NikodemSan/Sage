# Terminal-scoring overhead follow-up

- **Verified locally.** The retained correct engine passed all 15 regression
  checks in both legality modes, including 1,163 independent legality
  comparisons per mode.
- **Measured.** Across 18 openings, middlegames and endgames, two paired
  depth-11 trials put the checkpoint 12.70% and 11.63% behind the pinned
  original in elapsed time. None of four exact variants showed a convincing
  gain. The checkpoint remains the candidate.
- **Pending.** Repeat fixed-depth timing on the EPYC before deciding whether
  to advance to strength testing. See the [profile, trials and raw results](../research/experiments/codex/terminal-scoring/optimization/REPORT.md).

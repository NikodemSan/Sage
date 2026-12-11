# Legal en passant hashing

- **Reproduced.** The pinned Net 4 engine gave seven positions with illegal
  en passant captures the wrong identity, even when incremental and full
  recomputation agreed.
- **Verified locally.** The canonical-target fix passed 9,524 checks. Across
  24 positions at depth 11 it measured −0.91% paired elapsed time. The exact
  stateless variant also passed its checks and measured +0.59% vs baseline.
- **Pending.** The patch remains isolated and unpromoted. [Report, regression
  commands, alternative and raw results](https://github.com/NikodemSan/Sage/blob/bb98ccd25c64f2d1f53b042654f02d56bad59ccd/research/experiments/codex/ep-hashing/REPORT.md)
  are available for review. EPYC performance and strength are unmeasured.

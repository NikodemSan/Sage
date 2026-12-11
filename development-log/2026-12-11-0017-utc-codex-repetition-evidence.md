# Quiescence repetition branch published for review

- **Verified locally.** The separate patch passed 20 compiled checks. The pinned
  baseline failed eight. Across 21 fixed-depth positions, the paired median
  elapsed change was −1.55%, with identical moves, scores and nodes. Neither
  exact alternative showed a reliable gain.
- **Pending.** The patch remains unpromoted. [The report](https://github.com/NikodemSan/Sage/blob/20de47766de7f9e70ff6b63b6442323b7eb9e5bd/research/experiments/codex/qsearch-repetition/REPORT.md)
  links regression inputs, raw timing records, trial code and a reproducer for
  history-dependent ancestor TT reuse. EPYC timing is still pending.

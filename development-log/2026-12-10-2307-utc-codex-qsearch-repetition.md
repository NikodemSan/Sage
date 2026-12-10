# Quiescence repetition

- **Verified locally.** Eight compiled checks failed on the pinned Sage EPYC
  baseline. The isolated candidate passes all 20. It shares the repetition rule
  across search and quiescence and excludes positions across a null pass.
- **Measured.** In 12 paired runs over 21 depth-11 inputs, the candidate's
  median elapsed change was −1.55% with identical moves, scores and nodes.
  Neither exact alternative showed a reliable improvement.
- **Pending.** Review the patch and validate on the EPYC. A warm TT can still
  reuse a history-dependent ancestor bound. See the [report and reproduction](../research/experiments/codex/qsearch-repetition/REPORT.md).

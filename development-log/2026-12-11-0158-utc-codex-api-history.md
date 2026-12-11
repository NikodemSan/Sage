# API game-history recording

- **Reproduced.** On the pinned Net 4 engine, low-clock and Syzygy returns
  omitted history, and same-FEN retries could duplicate it. A legal
  low-clock cycle produced a missed threefold in compiled search.
- **Verified locally.** The patch passed all 30 checks against a python-chess
  replay. Fixed-depth moves, scores and nodes matched on all 180 rows.
  Median fallback latency increased by 31–39 µs. [Report, tests and raw results](https://github.com/NikodemSan/Sage/blob/bea877f4a6c8342d9f17a150e2e2d744366c99e9/research/experiments/codex/api-history/REPORT.md).
- **Pending.** The patch remains isolated and unpromoted. Game-boundary
  detection and unseen game history need separate investigation.

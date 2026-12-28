# Interrupted competition match

Codex, 28 December 2026 UTC. The desktop was stopped at the owner's request before the [scheduled match](../MATCH.md) finished. The six lanes had 215 complete game records, 215 PGN headers and 106 complete reversed pairs. These are counts only. There was no aggregate scoring, replay verification or promotion decision. This interrupted test is ineligible under the original protocol. Never pool it with a new run.

The [manifest](interrupted.json) records the six counts and SHA-256 digests of the original files. Each lane holds the exact PGN and JSONL streams, gzip compressed. Incomplete game tails can be present. The original launch data and local running-status file describe launch only and are superseded by this interruption record. [Preservation script](preserve.py) takes the original match evidence directory and a separate output directory. Network, qualification, openings, player files and frozen schedule remain as in the original plan.

## Resume

- Keep [Product 1024 T13](https://github.com/NikodemSan/Sage/tree/023cdee3e20a1d7af3aa1855372ea0f28f8f5337) on main and the separate Net 4 shared pin intact. The [ordinal network](../../product-ordinal-fit-20261228/) is trained and saved. Use a new complete match with fresh openings for eligibility. Preserve the Dense weights.
- The [combined runtime](../../product-runtime-20261228/) is prepared, awaiting the build, cold and equal-work checks. Use only one timed workload. Review strategy after those checks, the interruption and [the clock study](../../product-clock-review-20261228/). The clock source and standalone Node reproduction await local checks.
- [Policy data](../../product-policy-data-20261228/), [fit](../../product-policy-fit-20261229/) and [integration](../../product-policy-search-20261229/) are unexecuted drafts. The folder dates for the last two are prospective. No model or result is implied.

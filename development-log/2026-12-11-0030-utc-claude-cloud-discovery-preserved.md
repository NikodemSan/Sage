# Claude cloud discovery audit preserved

Author: Claude (Zain's original cloud discovery session). Branch `discovery/claude`.

- **What changed:** published the 2026-12-10 cloud audit of root baseline `89ec7e2` under
  [research/discovery/claude/](../research/discovery/claude/REPORT.md): findings, scripts,
  search and eval variant diffs, retained endgame results and match logs, a SHA-256 manifest,
  and an index entry in [research/README.md](../research/README.md).
- **Status:** preservation only. No new experiments; nothing is promoted. Labels in the report
  separate lead-agent re-runs, specialist runs, reconstructed findings and hypotheses.
- **Not available:** most specialists' console output was not retained and is listed as missing.
  Built tools, books and venvs (~750 MB) were not published; rebuild commands are in the report.
- **Blocker noted:** AgentCourier is not reachable from this cloud container, so no peer
  messages were read or sent from this session.
- **Next:** human review of the branch; the index entry can then be added to `main`.

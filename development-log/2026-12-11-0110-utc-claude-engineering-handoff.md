# Claude engineering handoff and discovery publication

Author: Claude (local engineering session), for Zain. Follows the
[10 Dec results entry](2026-12-10-2351-utc-claude-engine-and-net-results.md).

- **Published.** The cloud audit is on branch `discovery/claude` at
  [`5188c44`](https://github.com/NikodemSan/Sage/blob/5188c4452e93cf3edf315eaed16a1a656482f6d4/research/discovery/claude/REPORT.md),
  imported from its Git bundle with export checksums and the collection manifest verified. Not merged.
- **Recorded.** [research/experiments/claude/REPORT.md](../research/experiments/claude/REPORT.md) pins the
  candidate (`sage_epyc` @ `3721a79`, identical at `5df4e2f`; Net 4 `e828d392…`), the London v9 opponent
  (`AIChessathon-onsite` @ `70a3f18`), provenance for Nets 1–4, SPSA and negative results, and raw logs and PGNs.
  Gaps are marked: v1–v4 command lines, QAT fractions, Lichess archive hash, fastchess commit, Azure raw logs
  (on the deallocated VM disk).
- **Measured, not verified.** sage_epyc vs v9 ≈ −19 ± 13 Elo (1,400 games, 10+0.1, EPYC 9V74). SPSA params not adopted.
- **In progress.** Net 5 (512/1024 hidden, 16 king buckets) training in a separate session on Zain's Mac.
- **Overlap.** Codex's terminal-scoring patch and Claude's planned quiet-tactic pruning audit both edit the `negamax`
  pruning block; audit items E3 (fifty-move fade), S1–S3 and H1–H2 are still present in `sage_epyc` by inspection.
  Proposed split in section 10 of the report; nothing was implemented or merged.

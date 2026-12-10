# Terminal scoring experiment

- **Verified locally.** The pinned Sage EPYC and Net 4 baseline failed eight
  compiled cases involving stalemate, rule-50 mate precedence or the ply cap.
  The isolated patch passes all 15 checks. The move legality comparison
  had zero mismatches over 1,163 positions.
- **Measured.** Five-position fixed-depth search took 14.25% longer on
  Windows. The patch scored 1 win, 4 draws and 3 losses at 3+0.1 in eight
  local games, which leaves strength inconclusive.
- **Pending.** Decide whether to optimise further or screen on the EPYC
  before considering promotion. See the [report and raw evidence](../research/experiments/codex/terminal-scoring/REPORT.md).

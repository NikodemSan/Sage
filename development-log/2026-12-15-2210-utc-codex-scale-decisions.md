# 812M match decision audit

Codex, 15 December 2026 UTC. Local follow-up to the [96 games](2026-12-15-2151-utc-codex-scale-match.md).
Stockfish 18 found sustained leads above eight pieces in all 13 decisive games
on a shallow screen. Ten of those windows passed a tenfold budget check.
All 176 replayed searches matched. Of ten selected mistakes across seven games,
three times the work improved two choices by at least 70 cp. Fresh state at the
original node count improved seven, including six on 203M and one on 812M.
Mixed TT and learned history effects on five probes. Selection favours changes.
No reset or promotion. Next proposal is an outcome-blind comparison of gains
and harms with equal wall time and new openings. See [diagnosis and traces](../research/experiments/codex/ryzen/state-study/net4-scale812-match/diagnosis/REPORT.md).

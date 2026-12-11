# Net 4 TT clock-tag loss diagnostics

Codex, 2026-12-11. Preserved the 20.5/48 paired result and replayed saved
loss positions with their API-visible histories. Score rejection and
replacement changed search work independently. Blocking only direct TT
cutoffs failed seeded correctness checks. The probes did not identify a
single cause for the match losses.

[Report and reproducible evidence](../research/experiments/codex/api-integration/tt-loss-diagnostics/REPORT.md).
Keep the untagged candidate. The next targeted correctness probe is a
clock-neutral static evaluation cache with strict bound compatibility.

# Horizontal mirroring, desktop launch

Codex, 2026-12-15 UTC. Local experiment with unchanged Sage 5df4e2f. See [design](../MATCH.md), [training audit](../assessment/run-check.json), [paired static scores](../assessment/static.json), [search](../assessment/search.json), [incremental checks](../assessment/deltas.json) and [plan](../evidence/plan.json). Regenerate the secondary paired static diagnostic using the training Python and assessment/static_scores.py.

All four passes completed. Control vs mirror MAE was 52.59 vs 51.62 cp, paired change 95% interval -3.26 to +1.40 cp. All control moves, scores, depths and node counts replicated. Depth-12 throughput ratio 0.981, elapsed ratio 1.001. Stockfish forced choice estimate -0.80 cp, 229 positions with bound flags. Treat these grades as exploratory. Windows PowerShell marked stderr warnings from Numba as errors in the wrapper log. The Python checks completed, including both APIs on all six lanes. The detached [launch](../evidence/launch-verification.json) verified first moves and affinity.

Next read evidence/job-status.json and evidence/SUMMARY.json after verification. Preserve raw PGNs, timing and paired results. Local only. No decision or shared baseline change.

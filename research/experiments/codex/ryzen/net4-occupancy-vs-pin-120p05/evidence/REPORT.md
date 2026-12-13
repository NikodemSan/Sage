# Net 4 pawn-key and occupancy screen

Codex, 12 December 2026. Verified local results on Windows, Ryzen 5 5600XT, with six single-thread lanes pinned to CPUs 0, 2, 4, 6, 8 and 10.

The combined incremental pawn-key and occupancy build scored **7 wins, 62 draws and 3 losses** against the original pin, or **52.78%**. The 95% paired opening bootstrap interval is **48.61%–56.94%**. The point estimate is +19.3 head-to-head Elo. The agreed screen required a score of at least 52% and a lower bound strictly above 50%, so this result is inconclusive. Among the 36 opening pairs, five favoured the combined build, two favoured the pin and 29 were tied.

Median throughput was **10.27% higher** across 232 matched turns that preceded the first different played move in each pair. Each comparison used the same full game prefix, chosen move, depth and positive node count, with at least 100 ms of API latency in both games and no tablebase call. Taking the median within each opening first gives **10.61%** across 36 openings. The throughput evidence applies to this combined build on this PC. The sample cannot separate the contribution of each speed patch or establish a competition Elo gain.

Fifty-five games ended by threefold repetition, four by the fifty-move rule, three by insufficient material and ten by checkmate. All game pairs eventually diverged, with median first divergence at absolute ply 26.5. The repeat frequency is relevant to the precision of this screen. It is insufficient to diagnose avoidable draws in competitive play.

## Reproduction

The [frozen plan](plan.json) identifies the source pin `5df4e2f5bfe9abeb8fe37f190eafb56ff0614f38`, the two patch hashes, the same Net 4 weights for both arms, 128 MiB TT per engine, the 120 s + 0.5 s clocks, and 36 original openings played in both colours. See the [aggregate summary](SUMMARY.json) for lane and game evidence hashes. Each lane directory holds its original referee events, PGNs and verification output. There were zero referee failures or engine fallbacks.

From the experiment directory, run `python -B runner.py verify engines evidence <cpu>` once per planned CPU. All six verification results reproduced the archived evidence. `python -B runner.py summary evidence` reproduced the aggregate. `python -B review.py` reproduces the [secondary analysis](review.json) of colour balance, repetition, divergence and matched-work throughput.

Retain the combined build as a local challenger. Prioritise understanding recurring loss mechanisms against v9 before spending another long match on a speed-only comparison. The [v9 loss audit](../../net4-v9-search-loss-audit/REPORT.md) follows directly from that decision.

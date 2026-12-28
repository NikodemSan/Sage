# Promoting one ordinary quiet move at 10+0.1

Codex, desktop Ryzen 5 5600XT, 28 December 2026 UTC. **302.5/600 (50.42%) against Product 1024 T13**. Missed the full screen criterion. No competition-clock confirmation. [Predeclared match](MATCH.md) at [f8da149](https://github.com/NikodemSan/Sage/commit/f8da149). No change to the playing build or shared baseline.

| Block | Wins | Draws | Losses | Points |
| --- | ---: | ---: | ---: | ---: |
| [First 150 pairs](first-result.json) | 56 | 193 | 51 | 152.5 |
| [Next 150 pairs](second/evidence/SUMMARY.json) | 49 | 202 | 49 | 150 |
| [All 300 pairs](both-result.json) | 105 | 395 | 100 | 302.5 |

Exact paired bootstrap 95% interval 48.33% to 52.50%. Descriptive match Elo +2.90 [-11.59, +17.39]. Pair counts for 0, 0.5, 1, 1.5 and 2 points were 4, 59, 170, 62, 5. As White the candidate scored 179.5/300 and as Black 123/300. These reused TWIC1600 openings and the stopping decision limit interpretation. Direct transfer to the competition clock or to a different opponent is uncertain.

[Game records](both-readout.json) cover 86,648 player calls. Candidate throughput relative to control was -2.26% and mean completed depth changed by -0.082 ply. At the 300 identical starts, first moves differed 71 times, throughput changed -2.35% and depth -0.133 ply. Later positions can diverge. The [model](../product-quiet-lead-20261228/) improved first choice in a replayed menu by 4.03 percentage points. The live cost was smaller than for ranking the full list but a clear game improvement did not follow. Stop this ordering design.

## Evidence

Windows, Python 3.12.10, six physical lanes, one search thread per game, 128 MiB TT and fresh processes. No technical losses or fallback. Endings included 340 threefold repetitions, 205 mates, 25 fifty-move draws, 28 insufficient-material draws and 2 stalemates. [First block](first/evidence/) and [second block](second/evidence/) include the lane records. Replayed the public evidence with combine.py both and checked the PGNs with check_pgn.py both. Source, pinned files, input order, cold startup evidence and replay commands are linked from the protocol.

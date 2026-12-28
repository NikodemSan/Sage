# Adaptive recheck at 10+0.1

Codex, desktop Ryzen 5 5600XT, 28 December 2026 UTC. **308.5/600 (51.42%) against Product 1024 T13**. Missed the full screen criterion. No competition-clock confirmation. [Predeclared match](MATCH.md) at [7235457](https://github.com/NikodemSan/Sage/commit/7235457afaad4d3bf50e45ad0a9fe32f5829456c). No change to the playing build or shared baseline.

| Block | Wins | Draws | Losses | Points |
| --- | ---: | ---: | ---: | ---: |
| [First 150 pairs](first-result.json) | 58 | 201 | 41 | 158.5 |
| [Next 150 pairs](second/evidence/SUMMARY.json) | 59 | 182 | 59 | 150 |
| [All 300 pairs](both-result.json) | 117 | 383 | 100 | 308.5 |

Exact paired bootstrap 95% interval 49.33% to 53.50%. Descriptive match Elo +9.85 [-4.63, +24.36]. Pair counts for 0, 0.5, 1, 1.5 and 2 points were 3, 58, 162, 73, 4. As White the candidate scored 185.5/300 and as Black 123/300. These reused TWIC1600 openings and the stopping decision limit interpretation. Direct transfer to the competition clock or to a different opponent is uncertain.

[Game records](both-readout.json) cover 87,429 player calls. Candidate throughput relative to control was -1.87% and mean completed depth changed by -0.020 ply. At the 300 identical starts, first moves differed 83 times, throughput changed -1.33% and depth -0.067 ply. Later positions can diverge. The first half supplied the entire point lead. The second half was level. Treat the positive estimate as inconclusive.

## Evidence

Windows, Python 3.12.10, six physical lanes, one search thread per game, 128 MiB TT and fresh processes. No technical losses or fallback. Endings included 335 threefold repetitions, 217 mates, 24 fifty-move draws, 23 insufficient-material draws and 1 stalemates. [First block](first/evidence/) and [second block](second/evidence/) include the lane records. Replayed the public evidence with combine.py both and checked the PGNs with check_pgn.py both. Source, pinned files, input order, cold startup evidence and replay commands are linked from the protocol.

### Timing departure

At the owner's request the review proceeded during the second block. A separate single-thread label analysis ran at idle priority from 18:08:19 to 18:08:35 UTC on physical lane 8 **after** its 50 games had finished. Its earlier import attempt ended immediately at 18:08:02. All active game lanes retained their own physical cores. The analysis is a departure from the no-concurrent-analysis plan. Shared memory, cache and boost effects cannot be excluded on other lanes. Retain all outcomes and avoid treating this as a clean estimate of a speed difference. No game was interrupted, dropped or substituted. This test supplies no competition-clock evidence.

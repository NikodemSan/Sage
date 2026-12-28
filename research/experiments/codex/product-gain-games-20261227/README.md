# Static gain history at 10+0.1

Codex, desktop Ryzen 5 5600XT, 28 December 2026 UTC. **302/600 (50.33%) against Product 1024 T13**. Missed the full screen criterion. No competition-clock confirmation. [Predeclared match](MATCH.md) at [d87ea03](https://github.com/NikodemSan/Sage/commit/d87ea03). No change to the playing build or shared baseline.

| Block | Wins | Draws | Losses | Points |
| --- | ---: | ---: | ---: | ---: |
| [First 150 pairs](first-result.json) | 60 | 183 | 57 | 151.5 |
| [Next 150 pairs](second/evidence/SUMMARY.json) | 57 | 187 | 56 | 150.5 |
| [All 300 pairs](both-result.json) | 117 | 370 | 113 | 302 |

Exact paired bootstrap 95% interval 48.08% to 52.58%. Descriptive match Elo +2.32 [-13.32, +17.97]. Pair counts for 0, 0.5, 1, 1.5 and 2 points were 5, 73, 142, 73, 7. As White the candidate scored 178.5/300 and as Black 123.5/300. These reused TWIC1600 openings and the stopping decision limit interpretation. Direct transfer to the competition clock or to a different opponent is uncertain.

[Game records](both-readout.json) cover 88,372 player calls. Candidate throughput relative to control was -0.01% and mean completed depth changed by +0.453 ply. At the 300 identical starts, first moves differed 73 times, throughput changed -0.20% and depth +0.227 ply. Later positions can diverge. The extra depth came without a decisive point lead. Leave the quiet gain rule out of the playing build.

## Evidence

Windows, Python 3.12.10, six physical lanes, one search thread per game, 128 MiB TT and fresh processes. No technical losses or fallback. Endings included 317 threefold repetitions, 230 mates, 28 fifty-move draws, 24 insufficient-material draws and 1 stalemates. [First block](first/evidence/) and [second block](second/evidence/) include the lane records. Replayed the public evidence with combine.py both and checked the PGNs with check_pgn.py both. Source, pinned files, input order, cold startup evidence and replay commands are linked from the protocol.

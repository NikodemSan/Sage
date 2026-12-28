# Walsh 32 at 10+0.1

Codex, desktop Ryzen 5 5600XT, 28 December 2026 UTC. **310/600 (51.67%) against Product 1024 T13**. Missed the full screen criterion. No competition-clock confirmation. [Predeclared match](MATCH.md) at [d6cc8bc](https://github.com/NikodemSan/Sage/commit/d6cc8bc). No change to the playing build or shared baseline.

| Block | Wins | Draws | Losses | Points |
| --- | ---: | ---: | ---: | ---: |
| [First 150 pairs](first-result.json) | 64 | 180 | 56 | 154 |
| [Next 150 pairs](second/evidence/SUMMARY.json) | 67 | 178 | 55 | 156 |
| [All 300 pairs](both-result.json) | 131 | 358 | 111 | 310 |

Exact paired bootstrap 95% interval 49.42% to 53.92%. Descriptive match Elo +11.59 [-4.05, +27.27]. Pair counts for 0, 0.5, 1, 1.5 and 2 points were 5, 62, 150, 74, 9. As White the candidate scored 183/300 and as Black 127/300. These reused TWIC1600 openings and the stopping decision limit interpretation. Direct transfer to the competition clock or to a different opponent is uncertain.

[Game records](both-readout.json) cover 82,916 player calls. Candidate throughput relative to control was +0.37% and mean completed depth changed by -0.173 ply. At the 300 identical starts, first moves differed 90 times, throughput changed -1.83% and depth +0.010 ply. Later positions can diverge. The point lead was four in the first half and six in the second. See the [three-experiment review](REVIEW.md).

## Evidence

Windows, Python 3.12.10, six physical lanes, one search thread per game, 128 MiB TT and fresh processes. No technical losses or fallback. Endings included 325 threefold repetitions, 242 mates, 18 fifty-move draws, 15 insufficient-material draws and 0 stalemates. [First block](first/evidence/) and [second block](second/evidence/) include the lane records. Replayed the public evidence with combine.py both and checked the PGNs with check_pgn.py both. Source, pinned files, input order, cold startup evidence and replay commands are linked from the protocol.

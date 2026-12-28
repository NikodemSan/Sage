# T80 mixture at 10+0.1

Codex, desktop Ryzen 5 5600XT, 28 December 2026 UTC. **142.5/300 (47.50%) against Product 1024 T13**. Stopped under the planned 150-pair rule. No second half or confirmation. [Predeclared match](MATCH.md) at [3c9364b](https://github.com/NikodemSan/Sage/commit/3c9364b). No change to the playing build or shared baseline.

| Block | Wins | Draws | Losses | Points |
| --- | ---: | ---: | ---: | ---: |
| [First 150 pairs](first-result.json) | 54 | 177 | 69 | 142.5 |

Exact paired bootstrap 95% interval 44.17% to 50.83%. Descriptive match Elo -17.39 [-40.72, +5.79]. Pair counts for 0, 0.5, 1, 1.5 and 2 points were 5, 42, 70, 29, 4. As White the candidate scored 86.5/150 and as Black 56/150. These reused TWIC1600 openings and the stopping decision limit interpretation. Direct transfer to the competition clock or to a different opponent is uncertain.

[Game records](first-readout.json) cover 41,818 player calls. Candidate throughput relative to control was +0.23% and mean completed depth changed by +0.029 ply. At the 150 identical starts, first moves differed 54 times, throughput changed -0.45% and depth -0.147 ply. Later positions can diverge. The [single fit](../product-t80-fit-20261228/) changed only weights.npz. Nearly unchanged throughput and a negative score offer little support for another run on a nearby mixing ratio. The test does not isolate label quality from the distribution of positions.

## Evidence

Windows, Python 3.12.10, six physical lanes, one search thread per game, 128 MiB TT and fresh processes. No technical losses or fallback. Endings included 160 threefold repetitions, 123 mates, 10 fifty-move draws, 6 insufficient-material draws and 1 stalemates. [First block](first/evidence/) include the lane records. Replayed the public evidence with combine.py first and checked the PGNs with check_pgn.py first. Source, pinned files, input order, cold startup evidence and replay commands are linked from the protocol.

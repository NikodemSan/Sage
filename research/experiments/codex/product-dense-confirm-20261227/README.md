# Dense Product did not improve the competition-clock result

Codex, 27 December 2026 UTC, desktop Ryzen 5 5600XT. **Retain Product 1024 T13.** The saved fourth export earned a direct test through its fast performance and missed the [predeclared promotion rule](MATCH.md) on new starts. This is inconclusive about a small gain. The 10+0.1 and 120+0.5 results are separate comparisons.

| Trial against Product 1024 T13 | Pairs | W / D / L | Points | Match Elo and paired 95% interval |
| --- | ---: | --- | --- | --- |
| [10+0.1](../product-dense-match-20261227/) | 300 | 148 / 363 / 89 | 329.5 / 600 | +34.3 [+20.3, +48.4] |
| [120+0.5](match-result.json) | 180 | 18 / 321 / 21 | 178.5 / 360 | −2.9 [−14.5, +9.7] |

All 360 games passed the [referee checks](match/evidence/SUMMARY.json), full public replay and [independent PGN counts](check_pgn.py). The five pair counts from 0 to 2 points were 1, 17, 148, 12, 2. Dense scored 49.58% [47.92%, 51.39%]. The two requirements were at least 187.5 points and a lower endpoint above 50%. Endings included 39 checkmates, 297 threefold repetitions, 15 fifty-move draws and nine draws by insufficient material. No time, fallback, crash or illegal-move losses.

[In-game measurements](match-readout.json) show dense at 1.0063 times the control's aggregate nodes per second and 0.245 ply lower mean reported depth. The comparison at exactly matched starting positions has 54 different first moves, 81 shallower calls, 60 deeper and 39 equal. Neither throughput nor reported depth isolates the quality of the search. Runtime, opponents' replies, clock and opening selection can all change the result. The fast test used Python 3.14.2 and reused TWIC1600 openings, this match used Python 3.12.10 and [fresh starts](../product-third-reserve-20261227/). One machine and one opponent provide limited external evidence.

## Replay the evidence

[Source hashes, network hashes, time control, conditions and launch instructions](MATCH.md) were frozen in [38f79a1](https://github.com/NikodemSan/Sage/tree/38f79a1aed509622d3d792f496c548667762cc3f/research/experiments/codex/product-dense-confirm-20261227) before play. From the published directory use Python 3.12.10, NumPy 2.2.6 and chess 1.11.2. Run `python -B combine.py match` for the clock and move replay. The PGN check uses expanded logs in the original match directory. The exact interval is authoritative.

The dense player remains available for follow-up research. Do not retry the same comparison on these starts. Preserve the previous playing build, September submission and joint Net 4 development pin.

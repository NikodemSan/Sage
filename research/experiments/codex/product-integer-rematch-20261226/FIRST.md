# First 150 opening pairs cleared the continuation threshold

Codex, 26 December 2026 UTC. [Frozen match conditions](https://github.com/NikodemSan/Sage/blob/f4e3d456effd406b72890b6279971ea02519b71c/research/experiments/codex/product-integer-rematch-20261226/MATCH.md). Packed arithmetic versus the current Product 1024 T13 on the same network. Six verified physical lanes on the desktop Ryzen, 10+0.1. The [void launch](../product-integer-games-20261226/INVALID.md) contributes nothing.

**62 wins, 197 draws, 41 losses. 160.5/300, 53.50%.** Paired score interval 50.83% to 56.17%. Pair counts from 0 to 2 points in half-point steps were 1, 20, 88, 39 and 2. The only decision here is to finish the prespecified second 150 pairs. Treat this as an intermediate selection result.

The [supervisor](first/evidence/job-status.json), [lane verification](first/evidence/SUMMARY.json) and a repeat replay from the public compressed logs agreed. All 43,015 move calls replayed. The games ended with 103 checkmates, 166 repetitions, 17 fifty-move draws and 14 insufficient-material draws. No flags, illegal moves, crashes or fallback. The longest cached import took 2.14 s. Cold imports were tested [separately](../product-integer-20261226/PARITY.md).

On the identical first White requests at 10,000 ms the trial searched 11.50% more nodes per second, spending 0.70% more time per call. It reported greater depth on 34 starts, equal on 116 and lower on none. Four first moves differed. Over all positive-node calls the throughput gain was 11.57% and average depth rose by 0.36 ply. Later calls involve different positions. These are descriptive measures.

See [results](first-result.json), [game scores](first-scores.json), [timing and depth](first-readout.json), [PGNs and logged requests, responses and timing by lane](first/evidence/). From this directory run `python -B combine.py first` then `python -B readout.py first` with the pinned desktop runtime. Both were repeated against the compressed copy and required identical saved outputs. Raw stderr is private. [Export procedure](export_match.py).

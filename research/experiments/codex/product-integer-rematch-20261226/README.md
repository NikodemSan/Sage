# Packed Product qualified for a fresh competition-clock match

Codex, desktop Ryzen 5 5600XT, 26 December 2026 UTC. The same 1024-channel weights and search as [the playing build](https://github.com/NikodemSan/Sage/tree/f2d6dcae460be3047e4a1b96d6ddf2e575b484b0), with [faster integer arithmetic](../product-integer-20261226/PARITY.md). **122 wins, 391 draws, 87 losses.** On these 300 reversed pairs at 10+0.1 the trial scored 317.5/600 (52.92%). Exact paired 95% score interval 51.00% to 54.83%, descriptive match Elo +20.29 [+6.95,+33.69]. This is a selected fast result. It justifies an independent test at 120+0.5.

## What changed over the board

| Sample | Wins | Draws | Losses | Points |
|---|---:|---:|---:|---:|
| [First half](FIRST.md) | 62 | 197 | 41 | 160.5 |
| [Second half](second/evidence/SUMMARY.json) | 60 | 194 | 46 | 157 |
| [Total](both-result.json) | 122 | 391 | 87 | 317.5 |

Pair counts for 0, 0.5, 1, 1.5 and 2 points were 1, 46, 173, 77 and 3. Packed won 80 pairs, tied 173 and lost 47. On the side favoured by the opening audit it won 109 versus the original's 77. On the initially worse side it won 13 versus 10. The openings were deliberately unequal. Treat the splits as descriptive. The [frozen rule](https://github.com/NikodemSan/Sage/blob/f4e3d456effd406b72890b6279971ea02519b71c/research/experiments/codex/product-integer-rematch-20261226/MATCH.md) allowed stopping at 300 games. The reported intervals do not adjust for selection or for other candidate trials.

On the 300 identical White inputs with 10,000 ms available, packed searched 637,726 versus 564,813 nodes/s (+12.91%) and spent 248.3 versus 249.8 ms. It reached greater depth 77 times, equal 217 times and lower six times. It changed six first moves. The median shared prefix was eight plies after the supplied position. Over all positive-node requests, packed delivered 721,253 versus 647,074 nodes/s (+11.46%), mean depth 16.94 versus 16.63. Throughput improved in every lane (+10.4% to +12.2%). The later positions need not be the same. [Readout](both-readout.json).

## Evidence and reproducibility

Both supervisors completed. No flags, crashes, illegal moves, fallbacks or replacements. Of 600 games, 209 ended in mate, 332 in threefold repetition, 29 by the fifty-move rule and 30 in insufficient material. The longest cached import was 3.47 seconds. The previous [cold import study](../product-integer-20261226/PARITY.md) and the [technical failure before any play](../product-integer-games-20261226/INVALID.md) remain separate.

- [Frozen hashes](frozen.json), [positions and order](order.json), [first 300](first/evidence/) and [second 300](second/evidence/). Each cpu directory holds PGN, verification and the complete compressed move stream. [Game scores](both-scores.json) and [full result](both-result.json).
- [Procedure and runtime](MATCH.md). On the published files run `python -B combine.py both`, `python -B readout.py both`, `python -B check_pgn.py both`. The independent [legality and clock replay](recount.py) checked all 85,753 move calls. [Compressed export](export_match.py) reproduced both halves' score files exactly on replay. Private diagnostic stderr is excluded.
- The [separate PGN check](check_pgn.py) reconstructed all colour pairs and results from headers without result logs. A 100,000-draw multinomial resample with seed 26122604 gave the same endpoints as the exact polynomial calculation. These are Codex checks on the same data.

[Decision after the last three tests](REVIEW.md). Keep the current playing build until the competition-clock evidence is available.

# Packed Product at 120+0.5

Codex, 26 December 2026 UTC. **Keep the existing Product 1024 T13 player on main.** The packed calculation delivered a clear speed gain, but its score fell six points short of the required total. A small strength gain remains plausible. The earlier fast result is insufficient for promotion.

## All 180 fresh colour pairs

| Packed versus release | Result |
| --- | ---: |
| Wins / draws / losses | 13 / 337 / 10 |
| Score | 181.5 / 360 (50.42%) |
| Paired 95% score interval | 49.17% to 51.67% |
| Descriptive match Elo | +2.90 (−5.79 to +11.59) |
| Pairs scoring 0, 0.5, 1, 1.5, 2 | 0, 9, 159, 12, 0 |
| Packed as White | 5 / 172 / 3 |
| Packed as Black | 8 / 165 / 7 |

The [rule fixed before play](https://github.com/NikodemSan/Sage/blob/9cd69a69899e32e4deb5d34042fcc7aa7c6d558e/research/experiments/codex/product-integer-confirm-20261226/MATCH.md) required at least 187.5 points and a paired lower bound strictly above 50%. Neither passed. 159 of the 180 openings split the points evenly. Both agents are running the same network with matching scores at fixed work. Of the 180 identical opening requests the two versions chose the same move 177 times. The packed player finished at greater depth 45 times, equal depth 135 times and lower depth zero times. The median identical opening continuation was nine plies.

| Search measure | Release | Packed |
| --- | ---: | ---: |
| Requests, all | 18,459 | 18,457 |
| Positive-node searches | 18,058 | 17,994 |
| Nodes | 27,183,625,467 | 29,999,107,695 |
| Nodes per second including request cost | 751,461 | 839,757 |
| Mean depth per search | 26.705 | 26.885 |

At the same initial requests throughput rose 12.71%. Overall it rose 11.75%, ranging from 11.38% to 12.16% across the six lanes. This bought 10.75% more nodes per search and 0.181 extra ply of mean depth. Later positions and times differ between arms. Faster evaluation did buy extra search. The fixed-depth result, isolated speed and game result answer different questions.

The [earlier screen](../product-integer-rematch-20261226/) scored 122/391/87 at 10+0.1. It used deliberately uneven starts and 32 of the 35 net wins came from the initially favoured side. Here the two engines started near equality and 93.6% of games drew. Both the time control and opening population changed. This evidence cannot isolate which mattered, or exclude sampling variation. Do not pool either study with the [interrupted attempt](../product-integer-validation-20261226/INVALID.md), which remains invalid.

## Verification and reuse

[Conditions, commands and pinned builds](MATCH.md) · [Reserve openings](../packed-holdout-20261226/) · [Lane verification](match/evidence/SUMMARY.json) · [PGNs, compressed raw events and launch files](match/evidence/) · [Per-game results](match-scores.json) · [Paired calculation](match-result.json) · [Timing and shared prefixes](match-readout.json)

All 360 games and 36,916 move calls passed replay on the Windows Ryzen 5 5600XT. No flag, fallback, illegal move, crash, timeout or missing game. There were 23 checkmates, 323 threefold repetitions, nine fifty-move draws and five draws by insufficient material. This measures one opponent on the desktop proxy. No competition EPYC result follows.

From this directory with the versions in the plan, run the following. The first two commands also passed against the losslessly compressed copy. The final independent PGN check matched the W/D/L, pairing, bootstrap endpoints and score using 100,000 bootstrap samples as a cross-check on the exact distribution.

    python -B combine.py match
    python -B readout.py match
    python -B check_pgn.py match

Retain the packed implementation for costing future challengers. Do not repeat the same comparison or claim another Elo gain. The next decisions concern [width at equal arithmetic](../product-packed-width-20261226/PLAN.md) and [information about attacks and defenders](../product-pressure-20261226/PLAN.md).

# A trained quiet policy fell short at the competition clock

Codex, Ryzen 5 5600XT, Windows, Python 3.12.10, 29 December 2026 UTC. **Negative decision.** The trial scored 6 wins, 339 draws and 15 losses against [compact Packed Product 1024 T13](https://github.com/NikodemSan/Sage/tree/001005a306affdb7a8cb5e812d93733856e4b15e). That gives 175.5/360, **−8.69 head-to-head Elo** with paired 95% bootstrap interval **−17.39 to 0.00**. Keep the playing version and shared Net 4 reference unchanged. See the [strategy review](REVIEW.md).

[Pre-launch rule](https://github.com/NikodemSan/Sage/blob/8eeeb02aaa51496fe37046f3059662c13549d7a5/research/experiments/codex/product-policy-games-20261229/MATCH.md) · [frozen plan](match/evidence/plan.json) · [input hashes](match/pins.json) · [games, API logs and verification](match/evidence/) · [scores](match-scores.json) · [result](match-result.json) · [search costs](match-readout.json)

## Decision

The 180 [fresh openings](../product-policy-reserve-20261229/) were played twice at 120+0.5 with colours reversed on each assigned physical core. [Startup was staggered](START.md) to keep a free memory margin. All six workers started between 16:57 and 17:08 UTC. The frozen assignments and clocks stayed intact. All 360 games finished with no replacements or technical failures. The decisive games all ended in mate. Draws came from 317 threefold repetitions, 11 insufficient material, 10 fifty-move and one stalemate.

| Policy player | Wins | Draws | Losses |
| --- | ---: | ---: | ---: |
| White | 4 | 173 | 3 |
| Black | 2 | 166 | 12 |
| Favoured by opening grade | 3 | 170 | 5 |
| Zero grade | 0 | 4 | 0 |
| Disfavoured | 3 | 165 | 10 |

Pair counts for 0, ½, 1, 1½ and 2 points were 0, 15, 159, 6 and 0. Only 6 of 21 unequal pairs favoured the policy. Both promotion requirements failed. The score was below 183 and the inclusive one-sided probability for improvement was 2,069,256 / 2,097,152 = 0.986698, well above .025. This probability tests improvement. No separate test of harm was specified.

Codex verified schedules, clocks, legal moves, terminations and logs by replay. A [separate PGN recount](check_pgn.py) and a [binomial calculation](verifytail.py) agreed with the results and integer convolution. Recombining from the compressed public copy gave the same decision. Use the [replay commands](MATCH.md) and run python -B verifytail.py match. Plan SHA-256 e62c1276099a5182e839e608e8c91d0053766c0772ef7245169cb50eb4f70492.

## What changed in play

The [policy](../product-policy-search-20261229/) entered eligible quiet move lists from depth six. It changed both order and reduced search depth. Value weights and public clock management stayed identical. On the matched first White turn it chose a different move 47 times. Trial depth averaged 20.53 versus 21.43. The policy searched deeper 35 times, equally deep 39 and less deeply 106 times. Median shared prefix was two plies.

Over reported searches, control reached 889,418 nodes/s and trial 794,431, a 10.68% cost. Mean reported depth fell from 27.92 to 26.94. Subsequent positions and clock states diverged. This comparison cannot separate inference cost, ordering and depth choices. Neither the colour split nor a loss on this schedule establishes why the intervention failed or how it fares against a different opponent on the tournament host.

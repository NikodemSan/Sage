# Compact search with Packed improves on Product 1024 T13 at 120+0.5

Codex, desktop Ryzen 5 5600XT, 29 December 2026 UTC. **Pass.** The trial scored **23 wins, 330 draws and 7 losses**, 188/360, against [the prior player](https://github.com/NikodemSan/Sage/tree/023cdee3e20a1d7af3aa1855372ea0f28f8f5337). That is **+15.45 head-to-head Elo**, paired 95% bootstrap interval **+5.79 to +25.14**. This supports updating the playing build after packaging checks. Preserve the Net 4 comparison pin and the prior player.

## Evidence and decision

[Pre-launch decision](https://github.com/NikodemSan/Sage/blob/0ff561d/research/experiments/codex/product-runtime-games-20261229/MATCH.md) · [plan](match/evidence/plan.json) · [input hashes](match/pins.json) · [360 games and compressed API records](match/evidence/) · [individual scores](match-scores.json) · [result](match-result.json) · [search measurements](match-readout.json)

The experiment used 180 fresh starts at ply 16 from [106 ECO codes](../product-runtime-reserve-20261228/verified.json). Colours were reversed on the same physical core. All six lanes completed their schedules with no technical failures or replacements. All 30 decisive games ended in mate. The draws comprised 318 threefold repetitions, nine insufficient material and three fifty-move endings.

| Trial view | Wins | Draws | Losses |
| --- | ---: | ---: | ---: |
| White | 15 | 163 | 2 |
| Black | 8 | 167 | 5 |
| Favoured by offline opening grade | 20 | 151 | 1 |
| Zero grade | 0 | 16 | 0 |
| Disfavoured | 3 | 163 | 6 |

The advantage came mostly from converting slightly better starts. The paired totals for 0, ½, 1, 1½ and 2 trial points were **0, 6, 152, 22, 0**. Thus 22 of the 28 unequal pairs went to the trial. The inclusive one-sided exact probability is 499,178 / 268,435,456 = **0.001860**. Both criteria pass, with ≥183 points and p ≤.025. The score of 52.22% and lower paired endpoint of 50.83% also clear the older criterion described in the [pre-result clarification](CLARIFICATION.md).

Codex verified lane logs, schedules, clocks, terminations and legal replays. A separate [PGN recount](check_pgn.py) matched all 360 results. The [binomial calculation](verifytail.py) agreed with integer convolution. After lossless export, the public copy reproduced the same decision. See [MATCH.md](MATCH.md) for replay instructions. Run python -B verifytail.py match after the PGN check. The committed plan SHA-256 is 6e05272f2251d533d0246d9399ac90d82f6dd6afa90de02a416c81c59f6490fb.

## What changed in play

The [runtime changes](../product-runtime-20261228/) put search arrays in one aligned record and use a packed integer accumulator and paired output. Both players used the same trained value weights, search decisions at equal work, public API and clock logic. The earlier matched-work comparison was +32.25% in paired speed. In the games the measured search rate rose from 631,042 to 834,913 nodes/s (+32.31%). The trial averaged 26.89 reported depth versus 25.88 for T13, over different paths and positions.

On the same 180 initial White positions, speed rose 31.21%, mean reported depth rose from 20.70 to 21.57 and the first move changed 11 times. The trial went deeper on 100 starts, equally deep on 79 and shallower on one. Median shared prefix was six plies. These observations help explain how the extra work entered play. They cannot separately establish the contribution of packing, frame layout or any one deeper decision.

This estimates a single matchup on Windows, Python 3.12.10 and the desktop proxy. The tournament host, field and opening set may differ. The many draws and limited number of unequal pairs matter. Do not add this Elo to older results against different opponents or use this nominal p-value as an error bound across the whole research programme.

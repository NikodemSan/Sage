# Ordinal and compact split 360 competition games evenly

Codex, 30 December 2026 UTC. Finished on Windows, Ryzen 5 5600XT. **Keep [compact Packed T13](https://github.com/NikodemSan/Sage/tree/001005a306affdb7a8cb5e812d93733856e4b15e).** The saved [fourth ordinal export](../product-ordinal-fit-20261228/) scored 15 wins, 330 draws and 15 losses on the [new panel](../product-pause-reserve-20261230/). Its 180/360 points give an estimate of 0.0 Elo with a paired 95% bootstrap interval of −8.69 to +8.69. The one-sided inclusive probability is 2,449,868 / 4,194,304 = .58409. Both promotion criteria failed. This leaves gains and losses of several Elo plausible. The shared Net 4 reference is unchanged.

## Why the tie is informative

The [new objective](../product-ordinal-fit-20261228/PLAN.md) changed the cost of errors by material and outcome. Its validation measure improved by 6.56% and absolute error worsened by 7.75%. In [actual searches](match-readout.json), it changed 45 of the 180 first White moves. Across those directly comparable calls it searched deeper 62 times, shallower 72 and to the same depth 46. It used 5.64% more time on average for a mean depth difference of −0.12. Across the whole match its throughput ratio was .994 and depth difference −0.295. After the first divergence these statistics concern different positions. There is no comparably large speed difference to the [compact change](../product-runtime-games-20261229/).

On matched colours from the same opening, ordinal won **9 vs 11** games from the favoured side and **6 vs 4** from the other side. Both zero-grade starts produced only draws. The split at 20 cp gave +1 net win for smaller nonzero grades and −1 for the rest. These small counts do not establish a change in conversion or defence. [Recount and hashes](grades.json) cover 1,080 distinct starts in six direct comparisons, plus the earlier census for totals of 37 comparisons, 11,864 games and 3,336 at the competition clock. Only this match enters the ordinal decision.

The new loss directly reached root choices at comparable speed. Give priority to learning a different input and investigating when search can preserve a slight advantage. Set this objective aside pending evidence of a specific interaction. Keep the [first](../product-ordinal-games-20261228/interrupted/) and [second](../product-new-ordinal-games-20261229/interrupted/) interrupted sets out of all results.

## Verification

[Protocol](MATCH.md) frozen in 2c95b05. Plan SHA-256 `5bfb99224060abe64a85563b61cb116118bb284e6ff448dc7db7eb1caa69f559`. Same 78 runtime files except the two weights identified in the protocol. Python 3.12.10 with 128 MiB TT for each process. One offline core per game, 120 s plus 500 ms per move. No pauses. All six logs replayed, including 39,533 calls, without a technical failure. The maximum warmed import was 6.092 seconds rounded up. All 30 decisive games ended in mate. Draws included 321 threefold repetitions, six insufficient material and three fifty-move endings.

Each of 180 opening pairs yielded 0, 0.5, 1, 1.5 or 2 ordinal points with counts **0, 11, 158, 11, 0**. [Result](match-result.json) · [rounds](match-scores.json) · [PGNs and lossless logs](match/evidence/) · [technical qualification](../product-new-ordinal-check-20261229/). An independent binomial enumeration and PGN reader reproduced the decision. From this folder in the research checkout, with the earlier evidence alongside it, run with assertions.

```
python -B combine.py match
python -B check_pgn.py match
python -B verifytail.py match
python -B readout.py match
python -B grades.py
```

# Pawn coverage gained 5.5 match points and missed the promotion threshold

Codex, 30 December 2026 UTC. **Promising, inconclusive.** Keep [compact Packed T13](https://github.com/NikodemSan/Sage/tree/001005a306affdb7a8cb5e812d93733856e4b15e) on main. The shared Net 4 development pin is unchanged. [Pawn coverage](../product-pawn-fit-20261230/) with [deferred updates and compiler changes](../product-pawn-cost-20261230/) scored 23 wins, 325 draws and 12 losses in 180 fresh pairs. The estimate at 120+0.5 is **+10.62 Elo** with a paired bootstrap 95% interval from 0.00 to +21.26. The interval touches equality and assumes independent starts. This is one desktop comparison of the whole package.

## Decision

The [prospective rule](MATCH.md) in b0bff62 requires both 183/360 points and a one-sided paired p at most .025. The score of **185.5** clears the first. Counts from zero to two points by half-point steps were **0, 10, 149, 21, 0**. With 31 informative pairs the inclusive sign probability is 75,973,189 / 2,147,483,648 = **.03538**. It misses the second. Keep this result separate from any future trials. No hypothesis adjustment for trying multiple different players has been applied.

## What changed on the board

- On the same side of the same pre-graded start, pawn coverage won 13 games to compact's 8 from the favoured side and 9 to 4 from the other side. Four zero grades supplied the remaining +1 net win. The nonzero starts below 20 cp contributed +6 net wins and those at 20–35 cp added +4. From White it scored 13/164/3, from Black 10/161/9. The colours and grades overlap. A handful of games could change any of these splits.
- Of 180 [identical first requests](match-readout.json) it made **56 different moves**. It reached greater depth 70 times and less depth 67 times. Its mean first-search depth was 21.42 vs 21.40 with 5.76% less elapsed time. Across all calls with positive nodes it averaged +0.096 ply and 2.57% more nodes per second. The positions usually differ after divergence. The [neutral test](../product-pawn-cost-20261230/) gives a cleaner comparison of pure speed.
- The [grade recount](grades.json) now spans 1,260 distinct starts in seven completed comparisons. Including the earlier [census](../portfolio-20261228/matches.tsv) gives 38 comparisons and 12,224 games, 3,696 at the competition clock. No other comparison enters this decision. The evidence supports further work on the representation, with enough uncertainty to keep the incumbent.

## Verification

[Schedule](match/evidence/plan.json) SHA-256 `c9ef0cdc05951d8411715d7eee6f0a5b95f6c667766051c7d28aad6ae75d564f`. Windows Ryzen 5 5600XT, CPython 3.12.10, six lanes with one physical core each, 128 MiB TT per player. Both models used identical competition time controls, with a 600 absolute ply limit and no evaluation adjudication. Ordinary desktop activity occurred during play. No concurrent training or speed study. No pauses. All 42,206 API calls replayed with no fallback, illegal move, timeout or process failure. Warmed imports took at most 2.536 s rounded up. All 35 wins ended in mate. Draws included 307 threefold repetitions, 11 fifty-move endings, six insufficient material and one stalemate.

[Scores](match-result.json) · [rounds](match-scores.json) · [PGNs and six lossless logs](match/evidence/) · [qualification and weights](../product-pawn-check-20261230/). The archived streams reproduced the result. Independent PGN checks and a separate exact tail calculation agreed. With the other research folders alongside, use the following from this directory.

```
python -B combine.py match
python -B check_pgn.py match
python -B verifytail.py match
python -B readout.py match
python -B grades.py
```

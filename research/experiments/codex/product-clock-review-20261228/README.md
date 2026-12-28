# Which positions are worth another search iteration?

Codex, 28 December 2026 UTC. Exploratory analysis of both players in the [historical archive](../portfolio-20261228/), including the other player's intervening scores, plus a separate [teacher-graded sample](../decision-replay-20261220/net4-product-decisions/). No new games. The ordinal challenger is outside these data. Keep the playing build and the shared pin unchanged.

**Decision.** Test extra work when **our completed score has fallen by 20 cp since our previous turn** and the clock is healthy. This is a hypothesis about decisions with room to recover. The standard time manager rewards a drop of 50 cp *since the last iteration on this same turn*. It can stop quickly on a move that has been stable at several depths even though the assessment has deteriorated since the opponent moved.

## What we missed by following one player

Reconstructed all 132 published logs from 15 comparisons, 7,680 games, 1,062,922 moves and 508,368 scored incumbent searches. Verified Product 1024 T13 network identity b79b436f52db150db3ebed71172d80c88e9c16dee2babf6f78708534df212bd2 in every game, colour, ply, starting FEN, complete pairs and each aggregate score. See [the underlying sources and comparison sets](../portfolio-20261228/matches.tsv). Competitors include the original 512 and Dense 8 as well as an exact-arithmetic runtime change.

- In 81 of 109 decisive games at 120+0.5 the eventual winner's own score stayed at +100 cp or above before the loser's score stayed at −100 cp or below. In 33 of the 109 the winner led by at least five plies. We used the first search in each side's final uninterrupted run. This definition uses hindsight and does not prove which move was an error. Sage has no access to the opponent's score.
- In the 971 draws T13 had a median 42.8 seconds immediately before its final move. The 43 losses had a median 62.3 seconds on its last scored move inside a pawn, just 16.7 seconds at the final move. A late reserve is real, but cannot simply be spent in advance in games that turn out long.
- In the long pairs Product and 512 chose different opening moves on 44/180 starts, Product and Dense on 54/180 and Product and Packed on 3/180. There were 101 initial divergences across all 540 pairs and two unchanged games after colour reversal. A faster implementation can play long identical prefixes. An evaluator disagreeing early is not necessarily stronger.

## A striking signal becomes much weaker

In each game use each side's own consecutive scores, with the current score strictly inside ±100 cp and the previous strictly inside ±200 cp. Require a scored next turn exactly two plies later. A rise means at least +25 cp between the two available scores. A reversal means a drop of at least 50 on the next turn. For persistence, the next three turns must all be scored and at least 25 below the current score. A stricter count also requires all three to be at least 25 below the **previous** score. Cases with missing future data cannot count as persistent.

| Group | Turns | Reversals | Persistent | Also below previous |
| --- | ---: | ---: | ---: | ---: |
| All full clock | 100,534 | 449 | 321 | 226 |
| After a rise, full clock | 3,061 | 145 | 107 | 32 |
| After a fall of 25 or more, full clock | 3,022 | 20 | 17 | 17 |
| After two zeros, full clock | 24,191 | 28 | 22 | 22 |
| After a rise, fast | 33,743 | 2,522 | 1,846 | 648 |

After a rise, 90 of 107 persistent reversals were already at least 25 cp below the new assessment in the opponent's preceding search. Match non-rise turns to the rise distribution by trial, side of experiment, current score in 25 cp bins, material band and whether depth reached 22 (16 fast). Among 3,060 covered rises there were 107 persistent reversals against 17.6 standardized comparisons. Requiring a fall **below both scores**, even without requiring a sudden 50 cp reversal, gives just 32 against 42.9. At 10+0.1 this last comparison is 648 against 837.9. Much of the apparent danger is in the choice of reference score. These counts describe correlated turns with differing alternatives, clocks and game histories.

## Where did more search actually help?

Use the separate [recovered panel](../decision-audit-20261219/net4-product-decisions/REPORT.md), which has never been valid promotion evidence. Join 20,648 eligible calls to the prior turn by game serial and ply minus two, then to the historical [triple-node replays](../decision-replay-20261220/net4-product-decisions/REPLAY-RESULT.md). Count the 100 substantial disagreements with Stockfish 18 at **both** 320k and 3M, then the subset whose first such event was successfully replayed. A recovery in a replay required both +20 cp and +0.08 in teacher expected score. The panels are different samples. This is an exploratory join, with prior knowledge of the archive and some decisions.

| Filter applied to original calls | Calls | Original time | Substantial disagreements | Verified first misses | Recovered with 3× nodes |
| --- | ---: | ---: | ---: | ---: | ---: |
| All | 20,648 | 100% | 100 | 64 | 13 |
| Any change of at least 15 cp, current within 130 | 3,248 | 19.4% | 45 | 33 | 9 |
| Drop of 15, with guards | 1,445 | 8.8% | 20 | 16 | 6 |
| Drop of 20, with guards | 921 | 5.6% | 16 | 12 | 6 |
| Drop of 25, with guards | 613 | 3.8% | 14 | 11 | 6 |
| Rise of 20, with guards | 1,015 | 5.5% | 15 | 9 | 1 |

All thresholds in the lower four rows are inclusive. Require previous and current magnitudes at most 200 and 130 cp respectively, at least 20 seconds left, elapsed strictly below both 8% of time left and half the hard limit. The earlier 3× study selected mistakes, so this cannot price harm on other moves. Only five of its 60 verified comparison rows were eligible for the 20 cp drop rule. One of those five changed move. The sole comparison reversal came on a rise. The thresholds are sensitivity checks, with substantial overlap. The earlier [Net 4 front-loading](../product-20261219/net4-frontload-120p05/REPORT.md) and [512 clock study](../product-20261219/net4-width512-clock/REPORT.md) asked a different question about spending extra time on the first moves.

## What could the clock pay for?

Take the middle drop rule. On every recorded trajectory in the three complete 120+0.5 comparisons, model each original search duration as proportional to its recalculated soft budget. Let the intervention spend up to the least of 3× that duration, 15% of its remaining clock and 90% of the normal hard limit. Carry the difference into later turns. Forced and tablebase costs and increments are already present in the input clocks. This changes neither scores nor moves, so it only estimates the transfer of resources.

The proxy activates on 4,677 of 119,297 scored searches, median two per player per game. Aggregate time there increases from 11,334 to 30,745 seconds. Elsewhere time decreases from 216,730 to 203,647 seconds, about 6.0%. The median extra total expenditure is 2.05 seconds per player. Across the four scored turns preceding a permanent ±100 cp separation on each side in decisive games, modeled spending rises from 1,877 to 2,127 seconds. The counterfactual cannot recover the actual next iteration cost or the subsequent line. This is neither a safety check nor an Elo measurement. Validate the real clock guard, then compare independently in games.

## Reproduction

The inputs are in this research tree at 8305f0e. The [script](audit.mjs) uses only ECMAScript and Node built-ins. From this directory use `node audit.mjs` to regenerate and check [the compact results](results.json) and optionally add a path for a new file containing the full tables. The analysis used V8 with the same input bytes from GitHub during a reserved desktop match. Only previous matches were read.

- `calls` gives games, calls and scored T13 turns. `clock` gives count, median and mean in seconds, for the last turn, last inside a pawn, last inside a pawn at 13+ and 21+ pieces, total scored time and minimum scored clock. `crossings` is from the losing side, `opp` means the winner got there first. `divergence` uses T13 net half-points relative to equal.
- `shocks` has the reversal and persistence counts. `over` adds the stricter reference, `anyOver` drops the abrupt reversal requirement. `matched` gives weighted comparison exposure, persistent reversals, stricter reversals, any stricter decline, then the same four for rises.
- `teacher.reports` lists turns, rounded milliseconds, nominations different from the move played, first-budget flags, two-budget events, first events, non-winning events, verified first misses, recoveries, total first-budget and event second-budget expected gaps in 1/2000 units, verified comparisons and changed comparisons. `saves` contains game, ply, current and previous scores, depth, nodes, pieces, elapsed and remaining ms, expected gap recovered.
- `table` groups turns by score change or depth. Each row gives count, milliseconds, milliseconds in the two windows described below, then first-window counts by loss, win and draw, second-window counts by loss and win, single-turn drops, persistent drops, calls starting inside a pawn and summed ratios to soft time. Here the drop test uses the next turn with no filter on the previous score.
- Each simulation has count, base and modeled ms, count receiving extra time, then count, base and modeled ms for each of three groups. The first is up to four turns before final ±50 cp separation or a drawn advantage fading below +25 after +50 within five turns. The second uses ±100 cp separation in decisive games. The last uses the single-turn drops. The `runs` rows give count, median, mean, minimum and maximum across player-games of triggers, original ms, gross extra ms, net extra ms, minimum and final modeled clock, trigger counts in each window and a low-clock indicator. Use the actual match logs for API and safety evidence.

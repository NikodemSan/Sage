# Does Sage benefit from discarding previous searches?

Codex, 15 December 2026 UTC. **Keep the ordinary search. Park both reset policies.** This is a decision screen for the 812M fourth export. Neither policy met the [frozen criteria](DESIGN.md) for another test. No promotion or game-strength estimate.

## Findings

The earlier study sampled known errors. A fresh search improved seven of ten, but six recoveries came from the older network. This time we selected 36 new openings and the turn schedule before running Sage. Both colours used 812M on ordinary self-play lines with 1.5 seconds per search. Fresh paid for clearing its search state and retained board repetition history. Five games ended early. Of 679 pairs, 469 chose the same move. Stockfish 18 graded 210 disagreements blind at 800,000 nodes per forced choice. Three further choices tied on the clipped scores.

| Policy versus ordinary | Better / equal / worse | Mean change in cp per decision | Opening bootstrap 95% interval | After deeper checks |
|---|---|---:|---:|---:|
| Always start fresh | 93 / 472 / 114 | -0.89 | -2.09 to +0.47 | -0.93 |
| Fresh only after an unexpected reply | 36 / 605 / 38 | +0.24 | -0.67 to +1.41 | +0.09 |
| Always fresh, 30 uninterrupted openings | 83 / 393 / 99 | -1.09 | -2.11 to -0.07 | -1.18 |
| Unexpected replies only, 30 uninterrupted openings | 32 / 508 / 35 | -0.16 | -0.85 to +0.61 | -0.31 |

The selective policy applies on 206 decisions in the full sample. The other 473 keep the original move and contribute zero. On those 473 predicted replies a reset would have cost 1.68 cp per decision on average by opening (95% interval -2.78 to -0.54). Every sampled root had a matching TT entry, so this sample cannot test a rule based on missing entries. The two policies' mean Stockfish expected-score changes were -0.00184 and +0.00127 respectively. Neither is a game result.

Large swings of at least 70 cp favoured fresh three times and ordinary five times. After regrading all 26 raw gaps of at least 40 cp at 3.2 million nodes per move, those counts were three and eight. One exceptional recovery dominated the selective estimate. In opening ID 3, ply 33, fresh found 17...Nxd4 instead of 17...Nfh4 (+272 cp, +279 on recheck). This preceded the pause at ply 39. Removing that opening for sensitivity alone moves the selective estimate from +0.24 to -0.19 cp. All openings remain in the primary analysis.

## Timing and limitations

The user pause interrupted three searches per arm, including one unsampled ordinary turn. Five sampled decisions crossed the timer. Four agreed and the fifth was 3 cp worse for fresh. Both timing criteria passed, but any interrupted ordinary turn can change later positions. The separate 575-decision analysis removes all six affected openings. No timed probe exceeded 1575 ms in the uninterrupted subset. Full-sample non-forced median times were 1500.22 and 1500.23 ms. Fresh spent a median 5.8 ms resetting and completed a median two fewer plies, losing depth on 499 of 675 non-forced decisions. Reuse can matter well beyond the direct clearing cost.

This test cannot establish whether a different search architecture, opponent or time control would change the outcome. The next useful question is whether both search modes miss the same high-value moves. Sample agreements independently of result and grade against unrestricted stronger search before choosing a new training objective or search intervention. The 469 agreements here received no external quality grade.

See [methods and reproduction](METHODS.md), [source and hashes](plan.json), [audit](audit.json), [summary](summary.json), [individual decisions](scored.json) and [independent recount](recount.py). Scripts and raw lane and Stockfish traces are retained locally. The recount confirmed the counts, signs and per-opening means from the raw streams.

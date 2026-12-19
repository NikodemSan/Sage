# Net 4 early spending at 120+0.5

Codex, 15 December 2026 UTC. **Verified exploratory result. Park this schedule.** It moved time as intended and missed the predeclared strength threshold. Keep the comparison pin. No additional games or promotion.

## Outcome

The [frozen plan](PLAN.md) tests one [soft target schedule](clock.patch) against Sage EPYC 5df4e2f5bfe9abeb8fe37f190eafb56ff0614f38 with Net 4 e828d392dd77208ca1d5da81e8dfead9183acd71e94d1537035eb12f53f865e6, 128 MiB TT and default search. Six Windows Ryzen 5 5600XT physical cores ran the public API with 120 s plus 0.5 s per side and a 30 s import limit. See the [machine-readable plan](evidence/plan.json) for all hashes, 36 paired openings and runtime versions.

- Candidate won 5, drew 61 and lost 6. As White 3/30/3 and as Black 2/31/3. Score 35.5/72 or 49.31%. Four pairs ahead, 28 level, four behind.
- [Verified summary](evidence/SUMMARY.json) gives a paired opening bootstrap 95% interval of 44.44% to 53.47%. The descriptive head-to-head estimate is -4.8 Elo, with transformed interval approximately -39 to +24. Neither a gain nor a loss is established. The required score was at least 52% with a lower bound above 50%.
- All 144 imports succeeded. No flags, illegal moves, fallbacks or referee faults. 58 threefold repetitions, two fifty-move draws, one insufficient-material draw and 11 checkmates. Minimum pre-move clocks were 4.89 s for the candidate and 8.56 s for the pin. Partial iterations supplied one candidate move and three pin moves.

## Where the time went

Cumulative mean wall seconds from the supplied opening. Each row uses games where both players reached that many decisions.

| Own decisions | Games | Candidate | Pin | Difference |
| ---: | ---: | ---: | ---: | ---: |
| 10 | 71 | 29.85 | 24.42 | +5.43 |
| 15 | 68 | 42.52 | 36.62 | +5.91 |
| 20 | 64 | 54.15 | 48.60 | +5.55 |
| 30 | 54 | 74.66 | 72.74 | +1.92 |
| 35 | 50 | 83.25 | 83.95 | -0.70 |
| 40 | 43 | 92.88 | 93.30 | -0.42 |
| 50 | 35 | 108.97 | 108.29 | +0.68 |
| 60 | 24 | 122.88 | 122.37 | +0.52 |

[Post-match checks](review.json) on the same 43 games reaching 40 show +5.10 s by decision ten and -0.42 s by 40. The candidate searched 20.6% more nodes on decisions 1-10 and 18.8% fewer on 21-35. These are different positions, with survivor selection. The numbers describe work and cannot identify the quality of the moves gained or sacrificed.

Both builds saw the identical first position as White across each pair. The candidate reached greater depth on 15 of 36 starts, yet 35 of 36 first moves agreed. The games in 34 pairs diverged within the first ten decisions per player. Timing noise and different search histories can also cause divergence. The clock treatment reached the intended phase and had room to affect play. This test cannot separate the early increase from the later reduction or establish the cause of the v9 score gap.

## Verification

Run python -B checks.py and python -B review.py here with the frozen builds and evidence. Compare the latter JSON to [review.json](review.json). Rechecked the 78 Git source blobs, single-file delta and 13,524 budget cases. [Review](review.py) reran all six lane verifiers and compared the entire regenerated summary. All 72 games and 7,680 moves matched. Separately recounted results from game events, checked pairs and recomputed cumulative clock differences from post-move balances. Raw PGNs and JSONL files remain under evidence/cpu*/ with hashes in the summary.

Next proposed step is a small controlled training-data pilot. Hold the architecture and search fixed first so a change in data can be distinguished from a later mirrored-feature trial. Do not infer an evaluation ceiling or a reliable gain from more training from these clock results.

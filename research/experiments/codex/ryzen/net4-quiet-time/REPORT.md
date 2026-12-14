# Does counting only quiet moves improve Net 4 at equal time?

Codex, 13 December 2026 UTC. Negative development screen. **Park the broad change and retain the pin.** The [earlier study](../net4-quiet-budget/REPORT.md) recovered two selected mistakes. On separate positions the gains and losses balanced among repeatable choices. The experiment failed its quality and timing criteria. It cannot establish an Elo difference or rule out a small gain.

## Design

The [patch](candidate.patch) counts only searched legal quiets toward late-move pruning at depth 8 or less. Captures and promotions no longer consume that budget. Reduction and futility calculations still use the original rank. Both timed builds are free of diagnostic hooks. Source sage_epyc at 5df4e2f5bfe9abeb8fe37f190eafb56ff0614f38, Net 4 SHA-256 e828d392dd77208ca1d5da81e8dfead9183acd71e94d1537035eb12f53f865e6. [Plan](plan.json) SHA-256 a6da56db13c6607dc8509999204419cd45e9e8023d341dacc056efad398a0246 was fixed before testing. It records file hashes, options and decision criteria.

- [The Week in Chess 1600](https://theweekinchess.com/zips/twic1600g.zip) supplied 8,895 games. [Selection](prepare.py) used seed 160013, ratings of at least 2250 on both sides, ten or more pieces, and at least two legal choices. Each of 144 games has a different ECO code and board after ply 16. There are 54 distinct opening labels. At turns 16, 20, 24, 28, 32 and 36 there are 12 positions per side. No engine or result filter. Starting at ply 12 exclude overlap with the three archived match sets and prior pawn-key decision tests by board, turn, castling and en passant. This does not test for overlap with network training. See [positions and history](timed-cases.json).
- On [12 separate controls](fixed-cases.json) the two clean builds matched the previous trace modes 0 and 4 on all 24 depth-14 replays, including every recorded iteration's move, score, depth and nodes.
- Windows, Ryzen 5 5600XT, one process per physical core on logical CPUs 0, 2, 4, 6, 8, 10. Python 3.14.2, Numba 0.64.0, NumPy 2.4.3, chess 1.11.2. Warm caches, default 128 MiB TT per Sage instance. Each decision starts from cleared game state, replays the history and searches the previous three own turns to depth 8. Only the final decision is timed. Hard 1500 ms, soft 15000 ms to keep the soft limit out of play, rescue disabled. Lane order ABBA or BAAB with traversal reversed in the second half. Two comparisons per opening. No retries. This isolates a decision budget and omits the full 120+0.5 game clock.
- Stockfish 18 AVX2 with one thread and 64 MiB hash cleared per search. On every disagreement use the full history, search unrestricted and force each distinct choice separately. Take unbounded scores at depths 20 and 22 of the same search, from the mover's perspective. These depths are correlated. A gain or loss needs at least 40 centipawns in the same direction at both depths. Agreements contribute zero. Average the two comparisons within each opening.

## Results

[Verified primary summary](summary.json) covers 576 legal searches. All root hashes and ply checks passed. The choices differed in 35 openings at least once. Both builds repeated their own moves on 140 openings, including 31 disagreements.

| Sample | Comparisons | Changes | Gains | Losses | Mean clipped cp D20 | D22 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| First pass | 144 | 34 | 4 | 3 | +0.74 | +0.17 |
| Second pass | 144 | 32 | 3 | 3 | +0.03 | âˆ’0.39 |
| Both | 288 | 66 | 7 | 6 | +0.38 | âˆ’0.11 |
| Stable openings counted once | 140 | 31 | 3 | 3 | +0.11 | âˆ’0.26 |
| Timing flags excluded | 214 | 48 | 7 | 4 | +0.70 | âˆ’0.15 |

Net (7 âˆ’ 6) / 2 = +0.5 openings against the required +3. The second pass was tied and the D22 mean was negative. Clipping limits each difference to Â±100 cp. Unclipped means were +0.51 and âˆ’0.014 cp. The candidate matched the unrestricted D22 move 28 times among the 66 differences, versus 18 for the pin. Agreement treats small and large mistakes alike. A 20,000-draw bootstrap resampling ECO blocks gave exploratory 95% intervals of âˆ’3.13 to +3.82 percentage points for gain rate minus loss rate and âˆ’2.81 to +3.01 cp for the two-depth clipped mean. The opening mix is deliberately diverse and does not estimate competition frequencies.

Median wall times were 1500.28 and 1500.31 ms for pin and candidate. Maxima were 1508.38 and 1512.84 ms. Mean completed depths were 20.26 and 20.22. Candidate finished shallower 110 times, level 75 and deeper 103, with 0.43% more nodes overall. Median CPU/wall was 97.89% and 97.86%. **37/144 openings exceeded the timing screen, limit 14.** A flag covers any arm below 90% CPU/wall or over 30 ms away from target in either direction. All 24 openings on CPU 0 were flagged, with medians of 85.40% and 84.37%. Early mate stops on cases 117 and 127 also triggered the elapsed-time rule. Retain every case. Excluding flagged openings still gives mixed scores. For future clock tests check availability per core before starting, keeping six where feasible.

## Deeper review after the primary decision

[Deeper grades](deeper.json) cover every different choice through D24 and all seven threshold cases through D26. At D24 the average over all comparisons was +0.43 cp and âˆ’0.00149 on Stockfish's expected-score scale. The latter is an engine model, with no calibration to Sage opponents. D26 is a selected subset. No retrospective change to the decision criteria.

| Case | Pin â†’ counter | D26 forced scores in cp | Interpretation |
| --- | --- | ---: | --- |
| E44 #7 | Qf6 â†’ Rxd6 | âˆ’443 â†’ âˆ’353 | Both deeply behind |
| E91 #10 | Bh3 â†’ Bf5 | âˆ’208 â†’ âˆ’116 | Most useful gain |
| C00 #61 | Ka8 â†’ cxb4 | âˆ’70 â†’ âˆ’199 | Largest modelled loss |
| A22 #77 | Kh7 â†’ Kg7 | âˆ’422 â†’ âˆ’365 | Both deeply behind |
| A36 #78 | Rf6 â†’ Rbd8 | âˆ’4 â†’ 0 | Earlier apparent loss disappeared |
| B32 #92 | Kf1 â†’ Rh8 | âˆ’414 â†’ âˆ’346 | One pass only, both deeply behind |
| B61 #107 | Bxb5 â†’ Rxb5 | âˆ’200 â†’ âˆ’287 | Both deeply behind |

C00 fell from 0.433 to 0.001 on the D26 model scale. E91 rose from 0.0005 to 0.135. These two cases dominate the practical interpretation. The other large cp gains left the same side in serious trouble.

## What drove the disagreements?

The [crossed replay](cross-plan.json) independently varied the earlier three searches and the current pruning policy. Use the lowest completed depth across both builds and passes, then read one more iteration. All diagonal replays matched both timed histories through every overlapping completed iteration. The [table experiment](mix-plan.json) used all 16 combinations of inherited TT, ordering tables (history, continuation, captures, counter), evaluation correction history and current policy, per position. The 28 combinations with unmixed prior state matched the crossed searches exactly. Hybrid states are diagnostic and may be unreachable in a game.

- [C00](raw/cross-61.json) had equal depth 19 twice. The pin switched from cxb4 to Ka8 at D15. The counter stuck to cxb4 through D19 and scored it level. With either prior state, switching only the current policy changed Ka8 to cxb4 at D19. At D20 the changed rule recovered Ka8 with pin history and still played cxb4 with its own history. With pin history and changed current rule, separate D19 root searches preferred Ka8 by 60 cp despite the ordinary miss. With both changes they preferred cxb4 by 27 cp. Forcing changes the tree.
- [E91](raw/cross-10.json) stayed on Bh3 at D18 when only the current rule changed. Changing only the earlier searches yielded a4, the unrestricted D22 reference. Both changes gave Bf5. With both changes the isolated D18 searches still preferred Bh3 by 41 cp. The benefit depended on how the moves competed in search.
- Across all seven cases the current change alone from ordinary history reproduced the candidate's timed alternative at common depth only in C00. In [C00](raw/mix-61.json) toggling only TT, ordering, correction or current rule changed the D19 move in 5, 4, 4 and 6 of eight combinations respectively. In [E91](raw/mix-10.json) the corresponding D18 counts were 5, 5, 7 and 5. These counts measure sensitivity and have no direction of quality. Neither a single defective table nor a general reason to search more quiets follows.

**Next priority.** Trace the first decisive reply under competing root choices on the pin. Start with the E91 miss and the C00 successful defence as a control. Compare the ordinary narrow-window search and a full-window replay from the exact pre-move state, then check any recurring failure on archived playable mistakes. Distinguish a reduced search that misses a better move from a line Sage still misranks with a full search. Require a repeatable predictor available during play before testing any selective change. No full match for this counter.

## Reproduction

With Python and chess installed, run `python -B validate.py` in the saved directory. This rechecks the primary summary, input digests, legal histories and principal variations, deeper forced scores and replay controls without running an engine. [Raw files](raw/) include iterations, timings, grading lines and the crossed and mixed results. Packaged worker logs replace the local experiment root with a relative prefix.

For a new experiment use a separate empty sibling directory with an empty raw directory. Copy the Python scripts except derive.py, which was used only to construct bench.py. Preserve exact script bytes. Use the original Windows Git archive line endings, a sibling Sage checkout one level above the experiments parent, the earlier quiet-budget trace package with weights, the three original match evidence directories and the incremental pawn-key input files. Stockfish belongs under the sibling net4-search-scaling-inputs/stockfish directory, as in grade.py. Source ZIP, weights, executables and caches are omitted. The input ZIP is fetched and verified by prepare.py. The following sequence regenerates outputs. Wall times and the resulting moves can vary. The final diagnostic scripts target the seven original cases and deliberately stop if a fresh run selects a different set.

```powershell
python -B prepare.py
python -B bench.py verify
python -B bench.py timed
python -B grade.py
python -B review.py
python -B deeper.py
python -B cross.py
python -B mix.py
python -B validate.py
```


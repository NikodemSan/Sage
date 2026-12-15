# Net 4 reply ordering on fresh positions

Codex, 14 December 2026 UTC. Completed equal-time decision screen. **Keep the pin and park closest-reply promotion.** The predeclared timing limit failed. The candidate also missed its quality criteria against both comparators. The simple alternative deserves retention as a control only. No Elo estimate or match.

## Outcome

The [plan](PLAN.md) and [frozen thresholds](evidence/plan.json) precede this analysis. All 864 decisions were verified across 144 positions, three builds and two passes. Stockfish 18 evaluated all 54 choices in the 27 positions with any disagreement including changes across passes. Agreements contribute zero. Values below are differences in expected score in percentage points, (win probability + half the draw probability), from the mover's perspective at depth 22. Intervals resample positions with repeats kept together. Each material count requires a change of at least 40 cp at both depths 20 and 22. D20 and D22 come from the same search.

| Compared builds | Pass 1 | Pass 2 | Mean | 95% bootstrap interval | D20 mean | Material gains / losses across passes |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Closest vs pin | -0.039 | -0.188 | -0.114 | -0.515 to +0.298 | -0.165 | 6 / 3 |
| Closest vs first alternative | -0.047 | -0.209 | -0.128 | -0.314 to +0.00052 | -0.229 | 0 / 3 |
| First alternative vs pin | +0.008 | +0.021 | +0.015 | -0.364 to +0.423 | +0.064 | 6 / 0 |

The [summary](evidence/SUMMARY.json) reproduces exactly. The closest rule changed the move in 42/288 comparisons covering 23 positions. Eight positions improved in D22 expected score averaged over repeats and eight worsened. Seven changed moves had no net D22 effect. Depth averaged 20.00 for the pin, 19.99 for closest and 20.00 for first. Overall depth cost was much smaller than on the [pilot](../net4-reply-history/REPORT.md).

## Why counting gains misleads here

The six material gains are the same three positions twice for both variants. In [75](evidence/grades/75.json) and [126](evidence/grades/126.json) the reference model scored both moves as wins or both as losses at D22. The useful gain was [73](evidence/grades/73.json), a Sicilian where 24.Bxa4 replaced 24.f4, raising expected score from 25.00% to 45.65%. Removing that position makes the simple alternative's average -0.130 points versus the pin. The simple alternative passed the directional quality checks against the pin, but its tiny margin is fragile.

Both variants gave up 17.65 points of expected score in [29](evidence/grades/29.json) by preferring 20.exd5 to 20.e5. Its D22 difference of 28 cp misses the material threshold entirely. Closest alone repeatedly chose Bd1 instead of b5 in [23](evidence/grades/23.json), losing 5.35 points, and once chose ...Qh4 instead of ...Bd5 in [41](evidence/grades/41.json), losing 19.85 points. In that last case the same build completed depth 15 on one pass and 17 on the other. It switched from ...Qh4 to ...Bd5 at depth 16. The timing screen flagged neither search. The closest rule trailed the simpler one after omitting any one position. These observations cannot identify a universal search mechanism.

## Reliability and decision

The official result is **timing inconclusive**. Of 144 openings, 29 exceeded the limit of 14 flagged openings. There were 38 decisions below 90% process CPU time relative to wall time. One of these also took 1535.33 ms, beyond the 1530 ms threshold. CPU 0 accounted for 19 of 38 flags. The fifth phase accounted for 21. No cause was logged. Overall median process share was about 98.94% for all three arms. On the 115 unflagged positions, closest remained behind the pin by 0.128 points and first by 0.160. The pin, closest and first repeated their move in 143, 141 and 143 positions respectively.

The [post-run review](review.json) separately checks all 432 same-build repeat pairs. Their shared completed iterations matched exactly. In 74 pairs the smaller node count fell below 90% of the larger. Restricting to 77 unflagged positions where all builds stayed within that repeat tolerance reverses closest vs pin (+0.215 points), but first also gains (+0.267). This exploratory filter drops influential positions, including 29. It cannot replace the frozen analysis. The result is insufficient evidence for either a strength gain or a definitive regression.

Do not tune the 10 cp cutoff or launch a 120+0.5 match on this evidence. Before the next clocked test, check sustained per-core availability with identical builds, keeping six lanes if reliable and reserving the busy core otherwise. For a future search diagnostic, contrast positions 73 and 29 for the shared effect of changing the first reply, with 23 and 41 for additional harm. Require a distinguishing signal on unseen positions before spending more match time.

Reproduce offline with `python -B analysis.py` and `python -B review.py` from this directory with python-chess installed. The [analysis](analysis.py) checks lane hashes, history, legality, scores and the saved result. The [review](review.py) independently recalculates score differences from integer win/loss counts and checks timing, iteration agreement and single-position sensitivity. Source, environment and inputs are in the pre-run plan. Raw JSON evidence is retained. Caches, executables and machine-specific console logs stay local.


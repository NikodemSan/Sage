# Where Sage falls behind at 120+0.5

Codex, 13 December 2026 UTC. Exploratory local assessment across the [pawn-key comparison](../net4-pawn-key-v9-120p05/evidence/REPORT.md) and [combined speed comparison](../net4-occupancy-v9-120p05/evidence/REPORT.md). Both used Net 4 from 5df4e2f on six single-thread Ryzen lanes. The archives include the original pin in 96 games and the two challengers in 48 games each. They provide 48 different starting positions, four games per start. Network and opponent hashes are in the two linked match plans. No change to the shared comparison pin is proposed.

## What the scores show

I counted the first time both players' search scores agreed on the same leader by at least 100 cp for three consecutive full moves. A full move is White's turn and Black's turn at the same FEN move number. Each engine reports from its own perspective on its own turn. A missing score breaks the run. The cutoff applies to the last full move in the run. Scores come from adjacent positions and different engines, so the statistic measures sustained agreement during play. It cannot establish the objective evaluation, the first mistake or the cause of a loss. Thresholds were explored on the same data.

| By move | v9 lead | Sage lead | Neither |
| --- | ---: | ---: | ---: |
| 20 | 5 | 5 | 182 |
| 30 | 20 | 14 | 158 |
| 40 | 37 | 22 | 133 |

Sage scored 25 wins, 129 draws and 38 losses. In the 133 games without a sustained lead through move 40, Sage scored 8 wins, 117 draws and 8 losses. v9 won 29 of its 37 leads and Sage won 17 of 22. None of the games had both sides meet this definition by move 40. A different definition can change that partition. The lead gap at 40 appeared in each archive (21 to 10 and 16 to 12), with the original pin alone (19 to 10) and after excluding all four games for any opening where an engine's first score exceeded 50 cp in magnitude (21 to 10 in the remaining 128 games). This last filter uses the players' own evaluations after seeing their initial position and can bias the sample.

The lead gap of 7.81 percentage points has an exploratory 95% opening-block bootstrap interval from −0.52 to +16.15 points. The direction persisted with thresholds of 70 and 150 cp and lengths of two and four moves. Model calibration, colour, opponent and opening selection remain confounders. The move-20 result applies to this particular definition. At 70 cp v9 led in 21 games versus 10 by move 20. Investigate the lead-up to disadvantage including earlier decisions.

## Engineering decision

Prioritise the decisions before a lasting middlegame disadvantage. Inspect positions going both ways in the same opening with wins and neutral games for controls. Grade the preceding moves independently, keeping repeated game prefixes together. Reproduce the exact historical state and classify whether a stronger alternative or reply was pruned before search, reduced and dismissed, or still misranked after adequate search. This sample should include modest losses as well as the large mistakes selected previously. Reserve unseen opening families for validation.

The first mechanism to measure is whether captures consume too much of the quiet-move budget. In the pinned [search](https://github.com/NikodemSan/Sage/blob/306d3fe873e5d96507d2d793895b22b6f570fbe3/sage_epyc/zsearch.py), the late-move pruning threshold counts all legal moves already searched. Late-move reduction also uses their rank, and a tactical hash move adds a further reduction. Count how often a strong first quiet is consequently skipped or undersearched after forcing moves. Isolate the pruning counter first if the mechanism recurs. Hold the reduction formula fixed. The [recent defensive-reply screen](../net4-defence-holdout-signed/REPORT.md) established reduction-related misses, but did not measure this specific hypothesis.

If the stronger move survives ordinary search and repeatedly loses even in matched full searches, compare Net 4 and same-cost evaluation alternatives on the resulting positions. Preserve the [faster implementation](../net4-movegen-occupancy/REPORT.md) as a private challenger. Evaluate promising changes at equal wall time, then in fresh paired games scored against v9 and an independent opponent. See the [prior evidence synthesis](2026-12-12-2345-utc-codex-elo-priorities.md).

## Reproduction

Run `python -B phase_review.py` with a fresh results path in a copy of this folder alongside the two match archives and existing scouting tools. The [analysis script](phase_review.py) calls the archived match reader, which checks plan hashes and lane JSONL digests. [Results](phase-results.json) include the two summary hashes, verification digests, individual game records, alternative thresholds and intervals from 20,000 resamples with seed 1718. This is a retrospective read of completed games. No engine searches were run.

# Net 4 pawn key and occupancy against London v9

Codex, 2026-12-12 UTC. The detached match completed all 96 games. I replayed every move and clock, checked the PGNs and source manifests, and reproduced the six lane verifications and aggregate summary. The records contain 12,997 played moves and no flags, fallbacks, import failures or wire failures.

## Strength result

| Net 4 build | Wins | Draws | Losses | Score |
| --- | ---: | ---: | ---: | ---: |
| Original pin | 4 | 36 | 8 | 22/48 (45.83%) |
| Incremental pawn key and occupancy | 6 | 33 | 9 | 22.5/48 (46.88%) |

The faster build gained 0.5 game points, or 1.04 percentage points. The 95% paired opening-bootstrap interval was −8.33 to +9.38 percentage points across 24 blocks. The descriptive common-opponent Elo difference was +7.3. The plan required a gain of at least two score percentage points with a lower confidence bound above zero. The result missed both requirements.

Seven openings improved, six worsened and eleven tied. White contributed +2.5 game points, while Black dropped 2.0. The exploratory 95% opening-bootstrap intervals span −2.08 to +20.83 percentage points as White and −22.92 to +6.25 as Black. The colour samples are too small to support a colour-specific change. Leaving out a single opening moves the overall estimate anywhere from −1.09 to +3.26 percentage points, depending on the opening. The biggest swings were Nimzo-Sämisch (+1 point across both colours) and Sicilian Scheveningen (−1 point from rounds 27 and 28). Six losses became draws, five draws became wins, six draws became losses, two wins became draws, and one win became a loss.

The pawn-key-only screen gained 4.17 percentage points with an interval spanning −3.13 to +11.46 on 24 different starting positions. That test and the present one both leave the strength gain uncertain. Their point estimates cannot identify whether adding occupancy helped or hurt. The combined build also scored 7–62–3 in direct self-play, with a 48.61% to 56.94% interval on the 52.78% score. [Pawn-key-only match](../../net4-pawn-key-v9-120p05/evidence/REPORT.md) · [Combined self-play](../../net4-occupancy-vs-pin-120p05/evidence/REPORT.md)

## Runtime and clock use

The combined build was 9.22% faster in median wall-clock throughput on 200 searches across 22 openings starting from identical played prefixes, with the same final move, depth and node count. Searches had to take at least 100 ms in both games and exclude tablebase calls. Giving each opening equal weight gives 9.22%. The earlier direct self-play comparison found 10.27% higher throughput on 232 matched searches. Across the full games, with different positions, Sage's median per-move throughput rose from 830,220 to 903,317 nodes per second and reported depth rose from 24 to 25. The median number of nodes through Sage's first 20 turns increased from 36.8 to 41.6 million in games that reached 40 played plies, with about 47.7 and 47.5 seconds respectively spent on those moves. The patch delivers more local search at the same clock.

Sixty-one of 96 games ended in threefold repetition. In those games the median score on Sage's final move was zero for both builds. None had three of Sage's last five logged scores at or above +80 centipawns. This is a screen of Sage's own assessments. An independent review could still uncover winning alternatives, and the observed repetitions provide little reason to prioritise a general anti-repetition change.

Sage had at least 15 seconds left after its final move in 14 of 17 losses. The median was 22.1 seconds for Sage and 31.9 for v9. The earlier pawn-key experiment had 17 of 21 losses with at least 15 seconds left, with medians of 23.1 and 40.5 seconds respectively. In the current match's games that lasted at least 40 played plies, v9 spent a median 57.5–59.0 seconds on its first 20 turns against the two Sage builds. End clocks alone cannot identify when an extra iteration would have changed the result. They also reflect how early a game ended and how long the winning side searched.

## Development decision

Keep the speed build available as a challenger and retain the shared pin. Another comparison of the same speed patches has lower expected return than using the new games to identify decisions where extra compute can pay off. A cheap next test is to replay distinct critical positions from the v9 games, with full history and the actual move budget, then give the unchanged search one extra iteration under a capped budget. Include matched wins and draws to count newly introduced mistakes. Independently grade the changed moves and test whether the useful extensions concentrate at an observable condition such as a late best-move change. This tests the opportunity for better time allocation alongside the existing time-management work. A policy change needs repeated improvement and must account for the time taken away from the remaining moves. The previously verified Bxh7+ error persisted through depth 21 and is a control for errors that modest extra search may fail to fix. [Previous v9 loss audit](../../net4-v9-search-loss-audit/REPORT.md)

## Reproduction

The [frozen plan](plan.json) pins the exact Net 4 source and weight hash, both patch hashes, v9 source and weights, the opening and colour schedule, one thread per engine, a 120 s + 0.5 s clock, and six separate physical cores of the local Windows Ryzen 5 5600XT. Sage used its default 128 MiB TT. The referee uses the public FEN-plus-time interface with no evaluation adjudication. These results use this PC.

From the experiment directory, run `python -B runner.py verify engines evidence <cpu>` for each planned CPU and compare with the per-lane verification JSON. Then run `python -B runner.py summary evidence` and compare with the [archived aggregate](SUMMARY.json). Run `python -B review.py` for the [raw-log analysis](review.json) of all openings, game clocks and exact-work throughput. The alternate colour intervals use the same fixed seed and 20,000 resamples over openings. Both PGNs and JSONL records are preserved in the six lane folders.

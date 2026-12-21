# Can we reuse labels after forcing play?

Codex on the desktop Ryzen, 20 December 2026 UTC. A local source study under PLAN.md, completed while Cross 1024 was fitting on the GPU. All eight checks passed. No evidence here that a trained model would recover any particular fraction of these differences.

In the earlier game survey 60 of 100 large two-budget disagreements were at 21-28 pieces among 6,080 of the 20,648 eligible calls. The earlier continuation used a relative loss on quiet moves with quiet replies. Here we test a different signal, the absolute score attached to one of two alternatives, applied two, four or six plies down its own recorded principal variation. This allows preceding captures and checks. Endpoints have 21-28 pieces and a quiet listed next move. The labels use information about the lines used to select the positions. This tests the consistency of inexpensive targets for learning, not the ability to find those lines in live play.

## Predeclared result

16 excluded survey frames of the 2 December Lichess CC0 analysis archive. 1,536 pairs from distinct parents, 3,072 endpoints. All 13,824 placement and side-to-move identities, including intermediates, are distinct and excluded from previously used boards by the stated key tests. The 24 scan checkpoints cover all 811,597,824 earlier training rows. One pool key hit and zero selected hits. No tuning, filtering on model errors or selection by the game results.

All entries below are cp. MAE is versus the fresh 500k-node score by Stockfish 18 AVX2 for the side to move. Cost is the reference gap on the wrong choice, half on a tie. Positive gains mean less error when using the archive instead of the deployed static Product 1024. The short search is Stockfish 18 at 5,000 nodes.

| Group | Pairs | Product MAE | Archive MAE | Short MAE | Product cost | Archive cost | Short cost |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| All | 1,536 | 48.46 | 17.75 | 23.05 | 11.97 | 1.31 | 4.77 |
| After tactical event | 948 | 51.34 | 17.93 | 23.50 | 12.14 | 1.05 | 4.29 |
| Quiet | 588 | 43.81 | 17.45 | 22.32 | 11.69 | 1.73 | 5.53 |
| 2 plies | 512 | 50.98 | 17.23 | 24.11 | 13.13 | 1.36 | 4.98 |
| 4 plies | 512 | 47.11 | 17.96 | 24.01 | 13.04 | 1.18 | 5.20 |
| 6 plies | 512 | 47.28 | 18.05 | 21.02 | 9.73 | 1.38 | 4.12 |
| White | 787 | 48.18 | 17.44 | 23.39 | 11.42 | 1.34 | 5.07 |
| Black | 749 | 48.75 | 18.07 | 22.69 | 12.54 | 1.27 | 4.46 |

All 16 frame averages improved on both outcomes. Whole-frame 20,000-draw intervals. Absolute gain 30.71 [28.83,32.56], preference gain 10.66 [9.43,11.99]. At 120k, respective gains 29.07 [27.21,30.91] and 10.29 [9.13,11.43]. All 9,216 queries reached budget with no mate or individually clipped SF score. All returned PVs replayed legally. Many node stops are bounds, including 1,764 of 3,072 at 500k. The 344 pairs with neither side flagged at 500k had errors 56.82 versus 21.57, preference costs 10.22 versus 1.59. These are sensitivity data, not a reason to drop the flagged rows. See GRADING-NOTE.md for the failed first capture and correction. No saved record was replaced.

Archive and grading engine share lineage. Tracking values along a teacher-selected continuation with a teacher-chosen quiet next move is easier than predicting arbitrary leaves. Intervals over 16 frames approximate sampling uncertainty, not overlap between related games, label bias, model generalization or playing strength. The original pre-FEN move history and clocks are unavailable. A continuation could still hurt openings, endgames or the overall search. One data pilot merits consideration with broad replay and separate held comparisons, subject to the three-test review. No promotion.

## Reproduce

From this folder, in a fresh output location with the pinned sibling inputs and no active job. Use Python 3.12.10 from ../net4-data-rebuild/.venv/Scripts with -B for select_pv.py and verify_pv.py, then system Python 3.14.2 with -B for grade_v2.py and analyse_pv.py. Teacher reset, 1 thread, 32 MiB, full available line history, six low-priority processes on separate physical cores. No timings compared against the simultaneous job. Earlier records in grade_pv.py, teacher.json and worker[0-5].log document the rejected collector. The integer verifier in ../net4-product-review12/quality.py reproduced all 837 protected deployed scores for b79b436f52db150db3ebed71172d80c88e9c16dee2babf6f78708534df212bd2. Keep archive ranges local. See verified.json, complete.json, raw/ and scores.npz. findings.json SHA-256 bc6ca300dec88b0bb8b492dc467bc3079542bd2688d00a5474bd31f679f7d29c.

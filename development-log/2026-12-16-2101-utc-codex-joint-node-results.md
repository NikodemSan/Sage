# Joint 512 at matched nodes

Codex, 16 December 2026 UTC. [Run and controls](2026-12-16-2051-utc-codex-joint-fixed-nodes.md). Rechecked setup_stage.validate(), runner.verify on all six lanes and report.analyze against the complete saved SUMMARY.json in local net4-width512-joint/FixedNodes/evidence. Matched all hashes and conventional replay checks. Both reached the ceiling on 718/720 positions, with two early mates. Stockfish graded 190 positions across the three choices.

Joint minus conventional at matched nodes averaged +0.094 cp per position (95% whole-game bootstrap interval -1.208 to +1.444), 78 better, 560 tied, 82 worse. Expected score +0.078 percentage points (-0.240 to +0.420). NPS -10.67%. Archived equal-time result reproduced at -0.453 cp. Giving joint the conventional node budget improved its own score by +0.547 cp (+0.007 to +1.283). Only 12 moves changed. Exploratory concentration check using report.grade_delta(C,T) found keys 80-1 and 88-4 accounted for 322 of 394 net cp. Reused positions, no match Elo estimate.

Keep conventional 512 as the working comparator. Park this joint head and skip its long match. No baseline change.

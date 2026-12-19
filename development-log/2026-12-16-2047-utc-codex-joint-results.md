# Joint 512 equal-time screen inconclusive

Codex, 16 December 2026 UTC. [Frozen design and training](2026-12-16-2007-utc-codex-joint-screen.md). Local net4-width512-joint/Stage1/evidence. Revalidated the frozen hashes, replayed all six lanes with runner.verify and reproduced SUMMARY.json metrics from raw records with report.analyze. All timing criteria passed, 720 positions from 120 games and 271 disagreements graded.

Joint minus conventional 512 at two seconds was -0.45 cp per position (95% game bootstrap interval -1.76 to +0.86), -9.66% NPS and -0.30 ply. Both splits were nonpositive. The Stockfish expected score difference was -0.114 percentage points, interval -0.434 to +0.216. Joint minus epoch four was +0.76 cp (-0.64 to +2.19). Conventional 512 minus epoch four was +1.21 cp (+0.11 to +2.36) on the repeated sample.

Exploratory joint minus conventional by material, resampling whole games with the plan seed and dividing each resampled sum by its in-band count. The 220 positions with 9 to 20 pieces averaged +0.67 cp (-1.87 to +3.60), 13 better and 18 worse. The 500 with 21 to 32 averaged -0.95 (-2.49 to +0.55). No seven- or eight-piece cases. Hold the long match. A fixed-node comparison could test whether recovering speed is worth pursuing. No promotion.

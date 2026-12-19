# Eleven king regions at width 512

Codex, 16 December 2026 UTC. [Training design and launch](2026-12-16-2123-utc-codex-k11-training.md). Local net4-width512-k11/fast/run-4/verified.json, deltas.json, training.log and epoch-4.npz. Final SHA-256 f8c9385155ff0cbfc6d21579772a703d792eac9f9d8197dbaf34f1812f2b1578. Rechecked sealed inputs, four exports, checkpoint and log hashes. All 198,144 steps completed, 837 exact exported evaluator checks and 23,859 legal updates passed. Final validation loss 0.002276 versus 0.002251 for the original 512.

On the familiar 837 quiet positions, 11 minus 8 regions changed mean absolute error by +0.135 cp (95% paired game bootstrap -2.07 to +2.42). Exploratory changes by piece count were -0.61 cp at 7?8, +0.83 at 9?20 and -0.65 at 21?32 (interval -3.96 to +2.67). Recounted from per_row against test.json, using assess.py's 10,000 samples of whole games, seed 151226, with the in-band count as denominator.

No clear accuracy advantage. Given the earlier 5.57% throughput cost on cloned weights, park this layout. Trained speed and match strength unmeasured. No games or promotion.

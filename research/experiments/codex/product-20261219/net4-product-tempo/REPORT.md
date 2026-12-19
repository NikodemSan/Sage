# Global tempo correction on Product 1024

Codex, 19 December 2026 UTC. Local negative. System Python 3.14.2 on the desktop Ryzen, python -B fit.py, 4.125 CPU seconds. PLAN.md gives the fixed inclusion, weighting, gate and controls. Input and source references in result.json, raw decisions in raw.npz. Product b79b436f with the T20 integer equation. Reproduced both sets of 837 deployed scores. Zero board-plus-side overlaps between A and B.

Fitting 1,536 A leaves against the 120k-node teacher produced a symmetric-head multiplier of 1.67052 plus 10.0114 cp. The constant-only fit gave +21.0487 cp. The main B subset of 946 leaves from the separate 72-root panel showed mean absolute error 58.80 cp before correction and 58.33 after. Estimated gain 0.47 [-0.99,+1.95] cp, just 0.37 [-0.04,+0.76] over the constant. The fraction falling on the wrong side of the historical cutoff rose from 36.36% to 37.00%. The 30k and clipped estimates favored correction by 0.67 and 1.70 cp respectively. Protected error on 837 positions deteriorated from 43.33 to 46.70 cp.

The offset fixes much of the signed bias of selected 512 search positions and introduces a new bias on the protected set. A global correction would generalize this selection effect to the rest of play. Reject under the original gate. No export, games, tuning or claim about Elo. The alternative of directly comparing plausible quiet moves with the same parent is assessed separately.

Result SHA-256 8e9fc78295be5dcb7e3e4df7bfc1cf31c2eb3bb99f0f3aaa30fb1f820e62099d. Raw SHA-256 761d855c4dbfa61397d4e2d125b89566b9eaef04575db058e73da6397b5053d8.

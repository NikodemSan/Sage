# Does the geometry of occupied attacks predict choice errors?

Codex, 20 December 2026 UTC. Prepared during Group training, for a decision after the current three-outcome review. One offline information test with Product 1024 T13 (b79b436f52db150db3ebed71172d80c88e9c16dee2babf6f78708534df212bd2 from 5df4e2f5bfe9abeb8fe37f190eafb56ff0614f38). No engine or training pipeline change. If the new network succeeds in games, give independent confirmation priority. No use of those starts. No selection based on live game scores.

## Motivation

Most of the 100 flags from the Product survey occur on crowded boards. [Single-row support](../net4-product-support/REPORT.md) did not explain them. The older [attack count fit](../../product-20261219/net4-width512-attacks/REPORT.md) used conventional 512, raw placement, attacking piece and target types, and absolute value targets from the Stockfish training shards. It did not resolve a positive decision effect. Here we measure the extra value of precise occupied contacts with their two squares, directly on relative choices, with a stronger parent and larger independent panel. The [Stockfish NNUE description](https://github.com/official-stockfish/nnue-pytorch/blob/master/docs/nnue.md?plain=1) provides a precedent for learning from attacks. Only a general idea is used. This program defines its own simple directed contacts and is separate from any game code. It learns neither a new search nor a full nonlinear network.

## Fixed analysis

Use the protected train split of 1,535,606 quiet sibling pairs in ../net4-sibling-source/pilot, original order. Treat both children as separate inputs to one antisymmetric comparison, second minus first in child perspective. Fit the residual of the clipped archive gap (teacher difference clipped to 300 cp each way minus the full deployed Product 1024 difference). Include one parent gap feature scaled by 128 cp. Resolve three fixed nested ridge regressions.

1. Placement includes each side-to-move oriented piece-square and its entries from both king-dependent perspectives, with separate offsets.
2. Counts adds occupied attacks by ordered source and target piece type and colour, including defences.
3. Geometry also adds both exact squares to the identity of each directed contact. Include first blockers for sliders, pawns, knights and kings, ignoring pins. No unordered pair or mobility features. A mutual contact produces two features.

Squared residual plus 128 times squared parameters throughout. Use a diagonally preconditioned conjugate gradient solve to relative residual 1e-6, up to 160 iterations, require measured residual below 2e-6. No model or penalty search. Compare continuous predictions for the fitted arms, exact integers for the parent. Require exact reproduction of the 837 protected roots and all old 203,908 static child scores. Compare sparse pair differences to independent python-chess on deterministic samples. Check archives and manifest hashes. Report training-only regularization, convergence, nonzeros and output hashes.

Compute choice cost as in ../net4-product-review12/SECONDARY.md (wrong sign pays the reference difference clipped at 300 cp, ties half). Primary is the mean cost over all 100,418 archive pairs, with 20,000 resamples of the 16 source frames. Secondary is the 1,536 independent regrades at 500k with 120k sensitivity. Also show 21-28 pieces, the other piece bands and gap MAE. No significance search on subsets. Report fractions changing ordering and gains against each control.

Only plan an explicit geometry feasibility prototype if the primary gain against placement is at least 0.23 cp and the gain over counts is at least 0.10 cp, each with a paired 95% lower endpoint above zero. Require positive primary gain relative to the unchanged parent, positive 21-28 piece gain over placement, and no deterioration exceeding 0.30 cp against placement on the 500k comparison. These are engineering filters given implementation and throughput risks. A negative result on an additive proxy cannot exclude all nonlinear uses of the information. The positions are deliberately quiet and selected. Ratings require games.

From a fresh isolated copy run system python -B probe.py check, then python -B probe.py fit. Use a single low-priority thread outside timed games. Preserve raw held predictions, coefficients, hashes, controls, failures and observed resource use. No automatic game or promotion.

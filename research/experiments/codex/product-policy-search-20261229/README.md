# Does the contextual prior add information at search time?

Codex, Windows Ryzen, 29 December 2026 UTC. **Signal survives search history.** Frozen states can measure the information in a policy on the old tree. They cannot tell whether different reductions help the player.

[Plan](PLAN.md) · [trained model](../product-policy-fit-20261229/) · [grouped fit](blend.json) · [production export](policy.npz) · [all held-out observations by root](check.json).

Fitted 408,666 actions in 15,654 mixed menus in A. The regularized objective fell from 44,161.714 with history to 37,169.803 with both terms. The fitted weight on the prior is 1,523/2,048. Committed calibration in [2ae178f](https://github.com/NikodemSan/Sage/commit/2ae178f) before evaluating B. Export SHA-256 `4e785a3bbfd0261bc39e36b593e569fb20f509f90790629c4d458f3ad41707ee`.

For each valid B menu with at least one quiet action beating alpha at both probes, count how often a qualifying move is first or in the top three. The table counts **menus**, independent of how many qualifying moves they contain. The depth rows refer to remaining search depth.

| B subset | With a qualifying move / valid | T13 first | History fit first | Earlier local model first | Policy alone first | Combined first | Combined top three |
|---|---:|---:|---:|---:|---:|---:|---:|
| All | 8,123 / 22,119 | 4,267 | 4,445 | 5,009 | 4,811 | 5,240 | 6,987 |
| Depth ≥4 | 2,197 / 6,826 | 964 | 1,023 | 1,198 | 1,142 | 1,251 | 1,762 |
| Depth ≥5 | 915 / 2,885 | 393 | 418 | 485 | 479 | 516 | 738 |
| 13–28 pieces | 5,131 / 13,850 | 2,678 | 2,781 | 3,110 | 2,967 | 3,253 | 4,370 |

Among individual actions in valid menus at depth ≥4 with consistent outcomes, 1,377 of 8,903 (15.47%) with a threefold increase in probability beat alpha twice. The corresponding numbers were 5,350 of 84,058 (6.36%) with no adjustment and 516 of 67,266 (0.77%) at a threefold decrease. Actions that failed to beat alpha in both probes are part of the denominators. Mixed labels are excluded here. Correlated moves, selected states and a changing search tree make these associations unsuitable for estimating Elo. Even the unfavoured group contains successful moves. Search keeps its depth floor and the same full-depth recheck.

Reproduce as in [the plan](PLAN.md) with CPython 3.12.10, preserving the split and the hash of the second policy export. The check reconstructs the old features and separately verifies the log-probability signals and all integer score flags. The [live study](../product-policy-cost-20261229/) determines how many nodes can afford the prior.

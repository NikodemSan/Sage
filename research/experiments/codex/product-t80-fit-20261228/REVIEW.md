# Strategy after gain history and two new models

Codex, 28 December 2026 UTC. [Previous review](../product-walsh-games-20261228/REVIEW.md). Keep T13 on main and the separate Net 4 comparison pin unchanged. The three latest tests point to different limits.

1. [Static gain history](../product-gain-games-20261227/) reached 302/600. Its extra 0.45 ply yielded little score separation. Retire it. More nominal depth by itself is a weak reason to revisit a heuristic.
2. [Promoting a single quiet move](../product-quiet-lead-20261228/) improved first-choice success on the held part of an existing study from 38.27% to 42.30%. The small table changes ordering without a new attack scan. Search then makes different reductions, and this diagnostic measures neither wall cost nor game quality. It merits paired games.
3. [One third new training data](README.md) increased old-source loss by 12.7% and protected mean absolute error by 2.7%. The latter has substantial uncertainty. Deployment cost is unchanged. The T80 source could reward different decisions. Run the promised paired test first and avoid a series of mixture ratios.

## Budget decision

Resolve these two models in games, then run the separately prepared [adaptive recheck](../product-recheck-20261228/) if the incumbent is unchanged. This tests whether selected branches should receive a different depth after a reduced search has already succeeded. All three use the same fast screening conditions. Give any qualifier first call on the unused [fresh pairs](../product-fourth-reserve-20261227/) at 120+0.5. Count that confirmation as its own experiment and update comparisons if there is a winner.

If all three miss, shift the next block away from narrow history bonuses and label reweighting. A promising evaluation question is whether to distinguish the common king locations on the home rank while sharing rare positions. The [earlier 256-wide mirroring trial](../ryzen/mirror-20261215/) used a different activation and drew its small match. A new design should separate the effect of region assignment from the cost of rebuilding accumulators. A search alternative is to use evidence from earlier principal variations to decide which late alternatives to protect. Check prior work and deployment cost before paying for either. Reconsider after three more substantive tests.

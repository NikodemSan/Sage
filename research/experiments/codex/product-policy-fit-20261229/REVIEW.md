# Strategy after the runtime match, move recovery and policy fit

Codex, 29 December 2026 UTC. [Previous review](../product-runtime-20261228/REVIEW.md). The [competition match](../product-runtime-games-20261229/), [move recovery](../product-policy-data-20261228/) and [contextual fit](README.md) change what is worth testing next.

## What the win establishes

The same decisions at equal work bought 32% more nodes per second and about one extra completed ply in play. The new [main player](https://github.com/NikodemSan/Sage/tree/001005a306affdb7a8cb5e812d93733856e4b15e) won 23 and lost 7. Only 28 of 180 pairs shifted the score. This is a strong result against the prior player, with considerable uncertainty in the size. Projecting an Elo return per percent speed to smaller changes would be unjustified. The [Packed-only match](../product-integer-confirm-20261226/) ended at 181.5. More cheap search remains valuable, particularly where it allows a better evaluator or changes what the search can afford to examine.

The [release check](https://github.com/NikodemSan/Sage/blob/001005a306affdb7a8cb5e812d93733856e4b15e/testing/product1024-compact-verification.json) also found a cold import over 30 seconds during a busy extraction and 23.38 s in isolation. The core, operating system and compiler matter. Reducing initialization time is worth revisiting on this new layout if it limits further search improvements. Verify on an isolated core. Neither time is a prediction of EPYC startup.

## What to spend on next

1. Try the new contextual signal in live search. Predicting which quiet move was played improved even after learning contact and displacement. The search may already infer this from history. Test the residual contribution in the locked two-way split, then spend games according to the technical limits. The consequential change is depth given to candidates missed by history. Ranking scores, old quiet tests and fixed-depth node totals cannot substitute for games.
2. Finish the unresolved [ordinal comparison](../product-ordinal-games-20261228/interrupted/) on fresh positions using the current implementation on both sides. Check the packed arithmetic bounds with the alternative weights first. Keep every interrupted result separate. No extra training is needed. Do not revisit the unchanged dense fit after the [completed direct comparison](../product-dense-confirm-20261227/).
3. If search cost permits, pursue a genuinely different value representation. [Pawn coverage](../product-pawn-contact-20261229/) lets a single occupied-square feature depend on nearby pieces before multiplication. Price the indexing with repeated baseline rows, and independently verify live changes with distinct rows. This attacks the middle-game problem identified in [the archive review](../portfolio-20261228/) without having to learn every relation from scratch or running a second full evaluator. Only spend GPU hours if it fits the competition budget.

Keep paired panels independent of any tuning. Retain the 180-pair decisions as fixed tests. A candidate can miss a small positive effect. Multiple candidates also create selection risk, so report the whole sequence. Do not count older short tests or fragments toward a new claim. Leave the jointly controlled Net 4 pin intact.

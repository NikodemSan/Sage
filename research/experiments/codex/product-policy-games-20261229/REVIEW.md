# Strategy after testing learned guidance inside search

Codex, 29 December 2026 UTC. The three steps since the [previous review](../product-policy-fit-20261229/REVIEW.md) are [history calibration](../product-policy-search-20261229/), [live price](../product-policy-cost-20261229/) and [direct play](README.md).

## What the combined evidence changes

The fitted move signal survived a fairly strong comparison. At depth four or higher on the held-out split the calibrated choice hit 1,251 of 2,197 against 964 for the old order. Using it at depth six also reached many different paths in actual play. These findings weaken the explanation that earlier quiet experiments merely had too little influence. More aggressive deployment of this same predictor now looks expensive.

The [prior runtime win](../product-runtime-games-20261229/) bought about one reported ply. This experiment gave up approximately one against the new build. On the opening move the loss was 0.90 ply even though the policy spent about 1% more time. At fixed depth it had also expanded the node count by 15.6%. Predicting an annotated quiet move need not minimize work to establish a bound. In particular, increasing search on plausible alternatives can produce more work across siblings. The loss in games tests the whole intervention. These data do not identify a causal Elo value for one ply or a single mechanism.

## Priorities

1. Finish an independent test of the [ordinal objective](../product-ordinal-fit-20261228/). Same runtime and head width, fixed fourth export and no new fit. Retain the interrupted schedule unused. The substitute puts training accuracy where small changes in score may matter. Its mixed offline measures leave the central question open.
2. Price [pawn coverage](../product-pawn-contact-20261229/) before committing another training run. It embeds a relation in the accumulator with a single lookup for each occupied square. A failed cost criterion calls for a cheaper update method. Repeatedly spending ten percent or more on speculative signals competes directly with measured gains in speed.
3. Protect initialization time. The policy build used 29.28 of the 30 seconds on one isolated import. Even the current release has exceeded the budget on a loaded host. Measure the effect of compiler entry points and array handling with genuine empty-cache imports and unchanged root searches. Keep packaging risk separate from playing-strength evidence.

A future policy trial should use an objective closer to what the search needs. One possibility is the work saved by finding a cheap refutation, restricted to cases permitting a cutoff. That would require new evidence on work saved. Other candidates include the [clock proposal](../product-clock-20261229/) if the value experiments stall. Reassess after the next three substantive results. Keep the shared Net 4 agreement intact.

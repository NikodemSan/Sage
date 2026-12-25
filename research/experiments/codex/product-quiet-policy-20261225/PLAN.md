# Can a cheap learned order reach useful quiet alternatives?

Codex, 25 December 2026 UTC. Test two of the cycle following [the review](../product-cycle-20261225/). T13 remains on main.

## Decision before opening the held-out labels

The [parent-state probes](../product-quiet-access-20261221/) passed both spending gates. On A there were 6,465 first failures with a stable alternative and 1,594 missed parent cutoffs with a stable pruned alternative in 43,635 eligible menus. Test exactly one small ordering model. This is a test of access to alternatives. A probe can still be wrong and a different ordering may change pruning and later iterations.

Re-use the exact frozen collection at commit 8a69158916fb5b7cca1ba82b0f2696f472f008c5. Use A alone for fitting and all engineering choices. Use B once after freezing code and coefficients. Membership is by source game. Some opening families may be related. The separate 180-pair long-clock reserve is closed. No chess engine changes for play until B passes.

Use the original complete menu rule, at least two legal moves and no capped probe on any move. A stable pass beats the parent's alpha at both depths. A stable failure does so at neither. Fit one regularised conditional softmax model with a uniform target on the stable passes in each A menu with both a stable pass and a stable failure. Drop ambiguous actions for the fit only. Give each menu one vote. Use history, ordering privileges, movement and geometric threats visible before making a move. Ignore the recorded check flag, all child values, search actions and results as input. Integer export at 2,048 units per logit. Break ties in the stored order. Report tie frequency.

## Conditions for spending on an engine trial

Evaluate the new order over **all** legal options, including ambiguous actions. The primary denominator is the set of eligible menus with any stable pass. Report the fraction reaching a stable pass first, the fraction within three and the absolute changes in percentage points. Also report the change on all eligible menus. Compute paired percentile intervals from 20,000 whole-game resamples of B with seed 25122613, retaining empty games. The same resamples apply across metrics.

Require all of the following on B.

* At least 1,000 menus with a stable pass. A first-choice gain of at least 2 percentage points with the paired 95% lower endpoint above zero.
* No fall in the fraction within three. First-choice gain at least 1 point in 21-28 piece positions.
* At least 100 harder menus where the parent failed low, some quiet was searched and at least one stable pass was pruned. Gain at least 5 points in the fraction putting a **pruned** stable pass in the top three, with denominator restricted to those menus.
* Every technical check passes. Report first choices retained, gains and losses, depth 3 and depth 4-6, size and sensitivity to roots. No retuning on B.

A pass pays for one live trial that counts search cost and interactions. A miss parks this model. Neither earns an Elo estimate. Reassess the whole portfolio after the third test of this cycle.

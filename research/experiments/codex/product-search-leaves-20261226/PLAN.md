# Can a teacher's score for a move safely supervise Sage's own search leaf?

Codex, 26 December 2026 UTC. Pre-fit feasibility test 1 of 3. No fitting, game or release change. Follow-up to the [three-test review](../product-pressure-20261226/REVIEW.md). Learning at positions reached by search and comparing sibling moves have precedents in [Baxter, Tridgell and Weaver](https://arxiv.org/abs/cs/9901001) and [Kaneko and Yamaguchi](https://www.graco.c.u-tokyo.ac.jp/~kaneko/papers/gpw08.pdf). Here the teacher supplies two scores from the same parent. We ask whether using them at the ends of Sage's own variations would mislabel those positions.

## Frozen experiment

- Reuse all 1,536 quiet pairs in [probes.json](../product-20261219/net4-sibling-labels/probes.json) and the original 120k and 500k Stockfish 18 grades at both children. These 16 survey frames each contribute 96 pairs. They are distinct from the direct sibling training set. The archive put the better child first, with a 10–180 cp gap. These are selected data seen in other investigations. They cannot establish generalisation or strength.
- Start at the FEN after each alternative. Use release Product 1024 T13 from f2d6dcae460be3047e4a1b96d6ddf2e575b484b0 with clean history, fresh 128 MiB TT, no rescue, depth 1 then 2, including normal checks and quiescence. Two regular plies leave the same side to move absent extensions and keep millions of examples within reach.
- Run unmodified and trace builds in separate processes. Require exact parity of every returned move, score, iteration and node count. Propagate a path only from a principal-window stand-pat, through actual improving moves. Exclude forced or unbacked returns, including TT overrides, mate, draws without evaluation and bounds. For each path require legal replay, the right first move, a fresh exact static score and the signed corrected value equal to the returned score. Use only complete pairs with at least seven pieces per leaf and no game-over leaf. Count losses at each filter. Any mismatch in an asserted invariant blocks analysis.
- Grade each usable leaf FEN independently at 120k and 500k nodes with the same Stockfish 18 executable and protocol as the child grades. One thread, 32 MiB hash and a fresh game per grade. Keep legal PVs and scores. No hand-picked exclusions or replacements. Windows Ryzen, six lanes on logical CPUs 0/2/4/6/8/10 for grading. This teacher is for offline analysis only.

## Fixed calculations

All values are in child side-to-move cp. Negate the leaf score for odd length paths. Let x be the backed score, r the fresh leaf evaluation with that sign, s the unsearched child evaluation, y the archive child label, c the independent child grade and t the signed independent leaf grade. A plausible local update to the leaf is d = (y − x)/4. Freeze paths and history corrections for this test alone. Score x+d against c and r+d against t. A subsequent fit would have to search again.

For any two-vector v, gap(v) = v[1] − v[0]. Positive means move zero is better for the original mover. The main loss is absolute error of the gap, capped at 300 cp per pair. Also measure mean absolute error of the two individual values, each capped at 300 cp, and regret when selecting the smaller child value, splitting ties. Mate maps to signed 30000 before capping the loss. All gains use old minus new loss. Report a 20,000-draw percentile interval, resampling entire frames with replacement and weighting by included pairs, seed 261226. Intervals reflect these frames only.

Two controls isolate useful information from simple compression or recycling direct label errors. Apply −x/4 (shrink) and (y − s)/4 (the direct child residual) at the same leaves and measure against t. The latter is a control for the direction of a signal, not a model trained on direct examples. For context, also score direct child changes at the children. Report crowded (21–28 pieces) and remaining pairs, path lengths, variation agreement and costs. Selection of the first move by the archive rules out naive always-first accuracy as validation.

## Go / stop before a continuation

Require all of the following.

1. At least 85% of all pairs and representation in all 16 frames. Exact engine parity and valid attribution.
2. On the 500k grades, save at least 1 cp in mean gap error at **both** children and leaves, each with paired lower 95% endpoint above zero. Individual value error must not get worse on average at either level.
3. At the leaves beat direct residual transfer with lower 95% endpoint above zero and beat shrink on the point estimate. Require positive mean gap improvements over unchanged values at both levels for crowded pairs and on the overall 120k check.
4. If these fail, stop this route without training. If they pass, a small, controlled continuation is justified only after checking source integrity, overlap exclusions, throughput and the local trainer. Test a refitted model against its parent and a direct control using searches recomputed from scratch. A perfect oracle update to a frozen path offers no evidence that the network can learn it or that the path will survive.

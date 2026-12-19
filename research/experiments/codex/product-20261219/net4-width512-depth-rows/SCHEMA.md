# Matched search samples

For each entry in roots.json use rows/{group}{i:03d}.npz. Load array x with allow_pickle=False. Rows are signed 64-bit integers. Per-root JSON includes node and sampling counts, timings, SHA-256 of the archive and SHA-256 of unmodified state bytes after both replays. See collect.py for the exact order. Each worker has its own env-*.json. The archive is a local diagnostic, with no teacher moves in play.

| Column | Field |
|---|---|
| 0,1,2,3 | parent hash, node count just before move search, parent ply, move |
| 4,5,6,7 | parent depth after IIR, full child depth, reduction, legal order (one-based) |
| 8,9 | combined quiet history, ordering score |
| 10,11,12,13 | parent cut flag, improving, noisy hash move, hash depth |
| 14 | parent alpha, so parent value strictly greater than this hits the cutoff |
| 15,16,17 | parent corrected evaluation, estimate after TT adjustment, best so far |
| 18,19,20 | child hash, parent piece count, double extensions used |
| 21 | child passed initial return and TT cutoff, with a usable static evaluation |
| 22,23,24 | child raw, corrected and TT-adjusted estimates from child's side |
| 25,26 | child TT flag and depth |
| 27,28,29,30,31 | natural first value and nodes, final value and nodes, interrupted flag |
| 32,38,44,50,56 | block starts, respectively original, reduce further, restore, full+1, full+2 |
| 62,63 | reserved zeros |

Each block uses six fields. Offset 0 indicates an attempted fork, 1 and 2 are first value and visited nodes, 3 and 4 are final value and cumulative nodes including any retry, 5 flags a probe cap. All reported move values have parent sign. Full+1 and full+2 search once. For moves that never reach the child adjustment point, deeper probes are intentionally absent. If an action is inapplicable its prediction and cost are those of the original. Empty blocks are zero and cannot be interpreted as scores.

ss holds the corrected estimate. It can differ from the estimate used to prune at a TT hit. With the null window the child beta is minus column 14. Thus child estimate plus column 14 is a positive margin when the child looks good for the opponent. The fork is taken after making a legal move. The TT is shared physically and scoped by a reverse-write log. Remaining state is copied. Original search observes no training policy. Running this analysis does not change deployed play.

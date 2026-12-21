# Which alternatives actually reach depth?

Codex, 20 December 2026 UTC. Third outcome of the current review. New observation only on the older Product 1024 competition-clock recovery panel. No games or shared engine changes. See ../net4-product-decisions/REPORT.md and REPLAY-RESULT.md. Prior node-matched records contain completed leaders but no trial depth or reply. That missing evidence motivates this replay.

## Lock

Use all 64 verified first substantial disagreements and the 60 verified same-game comparison decisions, including 59 complete pairs. Retain the six original exclusions explicitly. A comparison passed the earlier screening threshold for inclusion as an unflagged alternative. It need not be a correct choice. Keep the 13 recovered with three times the nodes separate from the 51 persistent misses. No replacements. Use only the earlier fixed nomination and the replies on the two earlier 3M-node SF18 lines. Product 1024 T13 from the hashed replay engine, 128 MiB TT, unchanged history and iteration/node limits. Reconstruct every necessary prefix with the original search history in order. Verify the exact target move, score, depth, nodes, generation and completed iteration sequence from the preceding replay, plus observable history for every earlier call. Reject and investigate divergences. No time comparisons. Preserve the reconstructed predecision arrays for controlled follow-up and the compact traces. The arrays are a local cache derived from the preserved history.

## Primary readout

At the final successful aspiration pass of the last completed iteration, did the nominated root move only get a reduced search and fail low with no follow-up at normal depth? Count each root once. Report the moves that reached unreduced depth, their windows, ranks and typical actual node spend. Split by persistent misses, recovered misses and comparisons, and separately by piece count. Show the same endpoint during the last four completed iterations. Distinguish a full requested depth on a null window from a full-window search or a short TT return. The recorded values outside a window are bounds.

Track the first reply on the forced teacher line for both the played and alternative moves on the final root attempt of that pass. Use the direct child only, excluding same-ply auxiliary searches. Split early returns, earlier reply cutoffs, per-move pruning, reduced-only and unreduced trials. Log aspiration retries, child reductions and extensions. Treat reply details, outcomes, static scores, and all breakdowns as exploratory. Controls have different material, time and selection. Earlier 3M-node prices are estimates. These samples cannot estimate population frequency or Elo.

## Spending rule

If at least 17/51 persistent misses end with only a reduced root try of the nominated move, including at least 8 on 21+ piece positions, use a targeted counterfactual to test causal relevance before designing any policy. Repeat only those decisions and corresponding eligible comparisons, match the actual predecision state, last iteration and aspiration window before changing one root reduction. Compare to an unchanged replay. Controls quantify changes on nonflags. Report search cost and changed choices. A teacher-informed intervention is diagnostic only. If rare, inspect whether a different concentrated failure on the played side justifies a test. Otherwise pivot. Review against all work after this diagnostic. New policies need independent decisions and time-controlled games.

## Reproduction

Windows, Ryzen 5 5600XT, system Python 3.14.2, NumPy 2.4.3, Numba 0.64.0 and python-chess 1.11.2. Six single-thread pinned workers on logical CPUs 0,2,4,6,8,10. Paths relative to this isolated folder. Use python -B build.py then python -B -u observe.py. The second command verifies input hashes, only resumes identical inputs, and stops on mismatches. Only the unaltered baseline is played here. No new Stockfish analysis.

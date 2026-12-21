# Learn the actual values of alternatives

Codex, 20 December 2026 UTC. Conditional plan prepared during the Cross 1024 run. Do not start a new fit or match until the three-study review and any timed work on the same machine are complete. This changes only deployed weights. No shared baseline change.

## Why one pilot

The old continuation compared *differences* after two quiet choices, discarding their absolute scores. It improved relative cost by 0.161 cp in 100,418 held pairs. In the saved SF18 500k probe its per-position MAE went from 49.82 to 50.09 cp. The archived absolute values themselves have error 17.10 cp there. Separately, propagated scores after two to six plies scored 17.75 against 48.46 for Product 1024 in 1,536 different pairs. See ../net4-product-review12/sources.py, sources.json and ../net4-product-pv-{quality,source}/REPORT.md. The latter dataset is almost entirely tactical after disjointness filtering. The two complementary datasets provide 3,803,338 endpoints, 2,399,178 at 21-28 pieces, with no teacher search required. Learning absolute values in both settings may help search decide when to prune, stand pat or search deeper at unchanged inference cost. The 500k scores are only proxies. A better fit to the Lichess distribution could fail to generalize to play.

## One candidate

Base is the locally trained Product 1024 T20, SHA-256 b79b436f52db150db3ebed71172d80c88e9c16dee2babf6f78708534df212bd2, paired with unchanged T13 on 5df4e2f5bfe9abeb8fe37f190eafb56ff0614f38. Use the original Adam checkpoint at update 198144, not the previous relative pilot. One QAT pass. No changes to layout, search, inference or original weights. One comparison against the original. No selecting steps. This tests the combined absolute teaching strategy, not the individual source or objective in isolation.

Use the 1,535,606 quiet training pairs from ../net4-sibling-source/pilot and the 366,063 other pairs in ../net4-product-pv-source in that order, then NumPy default_rng permutation of the concatenated pairs with seed 20122625. Each once. Respect both conventions by using each column 32 label in its actual side-to-move orientation. On these rows only, predict the deployed centipawn value using the continuous material and clock surrogate from the prior pilot, factor (208 + floor(nonking material / 120)) / 256 times (1 - halfmove / 212). Minimize squared differences of sigmoids after dividing predictions and scores by 400. No score conversion or game results on those rows. No preference loss. Group 4,096 pairs with 8,192 original replay rows, each error divided by 16,384. Retain the previous replay stream, seed 191226, 0.32 scale and 95/5 target mix. Mask protected and held keys. Cosine lr 0.00005 to 0.00001 over 465 steps. Retain masked final partial batch. CUDA rounding can differ. Only the final export is eligible.

## Spend rule before any fit

The primary test is per-position MAE on all 246,588 held endpoints (100,418 quiet pairs and 22,876 new pairs). Use raw deployed cp with full integer floors, no search. Also measure paired preference cost using magnitude of the reference gap up to 300 cp on a reversed choice, half on an exact tie. Pair order differs between sources. Compare each predicted difference to the reference difference with the same orientation. On archive rows neither target nor gap needs clipping. Merge the two sets by original frame ID before bootstrap. Draw 20,000 multinomial resamples of the 16 frames with replacement, weight pairs equally per draw, seed 20122626. Report paired 95% limits on reductions. Require all of these before spending a match.

- Save at least 1% of the held MAE. Positive lower limit, with both source MAEs lower than the parent.
- Save at least 0.10 cp of held preference cost with positive lower limit. No single source may lose more than 0.10 cp. A gain in score calibration alone does not warrant a match.
- The combined separate SF18 500k probes (1,536 pairs from each source) must show lower MAE and no more than 0.50 cp worse preference cost. Clamp each value on these probes to +/-500 and each teacher gap to +/-300. Report the 120k result without using it to select. These survey frames helped choose the source and are supporting evidence only.
- Original 262,144-row validation loss must increase at most 1%. Deployed MAE on 837 external checks must increase at most 1 cp. Prove parent score parity, optimizer round trip, fused and dense values and gradients (relative error below 5e-6), exported weights bound and integer equality including 23,859 legal updates and 25,541 independent queries. Verify the cost calculations separately before timed games.

The 1% and 0.10 cp minimum effects are spending criteria for an unchanged-speed net, not minimum Elo claims. A pass earns one fixed 300-pair 10+0.1 development game screen on the existing panel with verified technical checks and matched T13 conditions. Require at least 52% and paired 95% lower score above 50% to consider independent competition-clock confirmation against the strongest local reference. Keep every neutral or failed result.

## Execution

Use system python -B adapt.py to construct this isolated variant from the five pinned sibling scripts and local source fragments. Use ../net4-data-rebuild/.venv/Scripts/python.exe -B selftest.py for CPU-only checks. If selected after review, same venv with -B train.py check then train.py start. Pause, resume and status use the existing train.py commands. No data download. No launch from another script. Exact files and hashes are kept locally.

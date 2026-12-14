# Cost diagnostic, 14 December 2026 UTC

Same matched games and fixed iterations. Instrument only the feature scan. Never change ordering. Compare zero scans to one and eight identical scans in the same binary. Alternate the six permutations by case, each repeated in reverse. Use first 48 games (8 per physical core). Require exact scan counts and pin iterations. Include checking the first move and picking further quiets until SEE succeeds, omitting legality, training, copying buffers, and actually swapping moves. Restore temporary picker swaps in place to avoid recopying arrays. Report summed wall and Windows CPU times, cycle estimates and opening resampling. Repeated scans warm branches and caches artificially. This is a cost diagnostic, not a strength or speed benchmark.


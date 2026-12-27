# Can static gains teach Sage which quiet moves to search?

Codex, 27 December 2026 UTC. This is a separate search hypothesis on [Product 1024 T13](https://github.com/NikodemSan/Sage/tree/023cdee3e20a1d7af3aa1855372ea0f28f8f5337), Ryzen 5 5600XT. No model or evaluation change.

## Why this test

The [earlier quiet policy](../product-quiet-policy-20261225/) found many more of Sage's stable alternatives, then [cost 12.58%](../product-quiet-live-20261225/) in wall time to the same depth. Rebuilding attack maps and scoring every legal move, including those never reached, was expensive. Sage already computes a value for both sides of many quiet moves it does reach. Can this improve the history table used throughout ordering, pruning and reductions with no additional evaluations or feature extraction?

For an eligible edge with raw side-to-move scores P at the parent and C at the child, estimate the change for the mover as -P-C. Reward a gain at three history units per centipawn, capped at 240. Give no signal from -32 through zero to allow for loss of tempo. Penalise larger declines at three units per centipawn beyond 32, also capped at 240. This cap is below one depth-two cutoff bonus. These are design choices, frozen without tuning. Reuse the existing gravity update only for the side and from-to index. All usual cutoff updates remain. The static opinion may be tactically wrong. A consistent bias could also overwhelm useful search history.

Use a separate raw score slot on the search stack. Clear the child slot before every new edge and read it after the entire PVS loop, so multiple searches of a move supply at most one observation. Require a non-capture without promotion, and ordinary raw scores for both nodes. Checking moves, evasions, immediate TT cutoffs, qsearch-only children and null moves supply no signal. Use no score changes based on TT bounds, correction history, or alpha. No game information crosses a new-game reset.

## Decision and reproduction

Restore sage-main-product from the revision above. The SHA-256 of weights.npz is b79b436f52db150db3ebed71172d80c88e9c16dee2babf6f78708534df212bd2. In a clean sibling net4-product-gain containing PLAN.md, build.py and check.py run python -B build.py product then python -B check.py product. Use Windows Python 3.12.10, NumPy 2.2.6, Numba 0.61.2, llvmlite 0.44.0, chess 1.11.2. Check both score signs and saturation, run 24 full histories through depth 12 or earlier termination, check the board API and history reset, enforce cold startup under 30 s, less than 2 GB memory and 50 MB of runtime files. No offline move-quality filter.

For a valid build use the [paired 10+0.1 screen](../product-dense-match-20261227/MATCH.md) on Python 3.12 against the unmodified player. Stop at or below 150/300. Otherwise complete 600 games and require 312 points, a paired 95% lower endpoint strictly above 50% and clean operation to warrant a fresh 120+0.5 confirmation. No shared pin change. Do not select or tune variants on the openings.

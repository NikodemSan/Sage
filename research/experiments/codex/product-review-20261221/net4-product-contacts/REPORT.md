# Do detailed attacks change the ranking of quiet moves?

Codex, 20 December 2026 UTC. Offline research on Product 1024 T13 from [the frozen plan](PLAN.md). Exact directed contacts missed the required 0.10 cp gain over simple counts, reaching 0.09551 [0.0149,0.1793]. This small extra return does not justify the planned implementation work. **A simpler control is interesting.** A table using just piece locations and king regions gained 0.427 cp over the parent [0.317,0.530] and also helped on new labels. No games, strength claim or deployment.

Mean cp paid for picking the worse sibling, ties half and gaps capped at 300. Parent and three regression models on the same positions. Parent plus ordinary placement includes a fitted coefficient on the parent gap, as do both larger fits.

| Predictor | 100,418 archived pairs | SF18 120k | SF18 500k |
| --- | ---: | ---: | ---: |
| Product | 11.6115 | 11.8184 | 11.9951 |
| Placement | 11.1847 | 11.3079 | 11.3620 |
| Add counts | 10.8161 | 11.3685 | 11.5651 |
| Add geometry | 10.7206 | 11.3783 | 11.0723 |

With 20,000 paired resamples of the 16 source frames, counts gained 0.369 [0.283,0.444] over placement in the archive and geometry gained 0.464 [0.398,0.524]. All four other frozen geometry criteria passed. The three improvements over Product on 21-28 pieces were 0.412, 0.775 and 0.845 cp. On the same 1,536 positions evaluated anew at 500k, the improvements over Product were 0.633 [0.064,1.088], 0.430 [-0.521,1.333] and 0.923 [-0.074,1.860]. Source frames are disjoint from the 240 used for fitting. The two regrades share positions. Positions were selected for competing quiet moves and quiet replies. Losing or tactically unsound alternatives are underrepresented.

The fitted coefficients on the original score difference are about 0.354, 0.328 and 0.324. Positive rescaling alone cannot change a ranking. The table offsets are large relative to the shrunken difference, and absolute position values across material or moves are unconstrained. Applying that shrinkage to ordinary static scores could severely distort search. Test the unchanged ranking functions on choices made in games, including actual search leaves, before considering any use. This comparison does not price the work of maintaining attacks.

## Reproduction and verification

Use a clean sibling directory and the hashes in result.json. Ryzen 5 5600XT Windows, logical 11 below normal, CPython 3.14.2, NumPy 2.4.3, Numba 0.64.0, python-chess 1.11.2 and SciPy 1.17.1. See [numerical correction](NUMERICS.md) for the first attempt and preserved failure. The final commands are python -B longer.py check, python -B longer.py fit and python -B verify.py. Fitting and evaluation took 69.0 s elapsed, 68.3 CPU s and 1,627 MiB peak working set. All three solves converged to below 1e-6 after 255, 263 and 325 iterations.

All 204,745 old Product evaluations reproduced, with sparse features checked against python-chess and reversed order on 1,062 sample pairs across the splits. A separate pass checked the full decisions and recomputed predictions on 1,031 pairs per arm within 7.11e-14 cp. The result.json SHA-256 is 910c818e2ce8360eac22fafda6dd662c5001b0426be1cdbb23296ede623e7688. Coefficients, predictions, feature counts, intervals, logs, scripts and hashes retained here. Independent verification by a collaborator remains open.

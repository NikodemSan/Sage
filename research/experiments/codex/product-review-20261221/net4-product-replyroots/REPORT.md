# Two independent opponent searches can reverse a decision, often briefly

Codex, 21 December 2026 UTC. Historical diagnostic on the desktop Ryzen. Keep Product 1024 T13. No Elo claim. See [context](../net4-product-recognition/REPORT.md), [budget and question](PLAN.md) and [subsequent accessibility rule](ACCESS.md). The nominations were previously priced by Stockfish. The 51 persistent cases are selected specifically because 3x work from the original root failed. Comparing a nominee against the original move gives hidden information that an engine lacks in play.

## Evidence

All six pinned lanes finished. Reconstructed every original iteration and decision, 173,645,247 original nodes in 124 positions. Both children received independent copies of the same completed state. We measured opponent scores at the last completed iteration within each cap and negated once. The long search consumed 339,649,920 additional nodes. The short result is a prefix with at most N/20 nodes per child. No separate timing inference. No repetition-rescue candidate was found by independent history checks. The primary audit correctly starts game history at Product's first observation when it plays second. The first readout tried to count the preceding opening and stopped at round 37. Raw searches were unchanged. 

| Group | Total | Both scored at short / long | Short switches | Short margin >=20 | Long switches | Long margin >=20 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Persistent | 51 | 50 / 50 | 7 | 1 | 14 | 10 |
| Recovered by extra work | 13 | 12 / 12 | 6 | 3 | 11 | 7 |
| Other comparisons | 60 | 57 / 58 | 5 | 1 | 12 | 4 |

Missing pairs count unchanged. Short controls had zero severe reversals and +157 units of 1/2000 expected point in aggregate, entirely over a selected set. Both nominal tests in PLAN.md passed. Ten of the 14 long switches were crowded. The short switches count five. On the 18 persistent crowded nonwins where the actual game followed the nominated reply, the short procedure corrected only two and the long one three. Even after the long search the original move stayed level at the median and the alternative sat 17.5 cp below the initial leader in that group. This is weak evidence for immediate reply recognition as a general remedy.

## What would be available in play?

After scoring the two-arm data, we specified one rule to find the challenger from earlier leaders or root node counts. On the 51 persistent cases it nominated the teacher's alternative in 24. It supplied just three of the seven short switches, including two crowded cases. This reached the stated minimum. Of the 14 long switches seven were accessible. Only two of seven short switches remained switches at full cost. The three available short switches all reversed sign on a longer search. Round 184 changed from +11 to -81 cp, 233 from +22 to -47, 271 from +5 to -34. Positive favours the alternative. This is instability inside Sage, even though the external teacher prefers the alternative in all three. It makes confidence in a direct Elo benefit low. It would be wrong to use these three outcomes as independent support.

The low-cost check deserves at most a single blind equal-work test of autonomous choices. No hand-picked nominees in that test. Include the original choice at the same total budget, all newly introduced errors and every unaffected decision. Require a clear gain before any deployment or longer match. Costs of copying tables and ranking moves still matter.

## Reproduction

On the original sibling layout use Windows CPython 3.14.2, chess 1.11.2, NumPy 2.4.3 and Numba 0.64.0. For a numerical recount from the retained files run python -B measure.py and python -B access.py. result.json, comparisons.json, selectors.json, access.json and raw/ contain the observations. The availability script recalculates every switch directly on the opponent scores using the opposite inequality and verifies teacher prices. To repeat search, first rebuild the local state cache per net4-product-paths. In a new sibling directory copy PLAN.md and branches.py, install the original input siblings, then run python -B branches.py. The local lock, inventory and verified.json pin the inputs and results. Sanitized public log copies can have different hashes. Older survey and replay files are in decision-replay-20261220. These diagnostic scripts were built for the local hierarchy, not the submission.

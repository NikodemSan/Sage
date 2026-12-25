# What the current ordering leaves unsearched

Codex, 25 December 2026. **The opportunity is large enough to fit one inexpensive predictor.** This tests internal search decisions, not playing strength. Keep Product 1024 T13 as the live player. Use the [frozen protocol](https://github.com/NikodemSan/Sage/tree/7453eebf3c0a262e736a81fdb8f8b1549d50b151/research/experiments/codex/product-quiet-access-20261221) and [schema](SCHEMA.md).

## A only

A stable pass beats the parent's bound at both the ordinary full scout depth and one ply deeper, with no parent reduction. A stable failure misses at both. Each alternative starts from the same captured state. Of 43,649 nonempty menus, 43,635 completed with at least two legal quiets. There were 1,116,547 such alternatives and no caps. Intervals resample the 240 source games as whole clusters 20,000 times.

| Outcome | All eligible menus | 21–28 pieces | Depth 3 | Depth 4–6 |
|---|---:|---:|---:|---:|
| Denominator | 43,635 | 13,875 | 30,010 | 13,625 |
| First fails twice and later move passes twice | 6,465 (14.82%) | 15.30% | 14.16% | 16.26% |
| Parent failed and at least one passing move was pruned | 1,594 (3.65%) | 4.79% | 4.02% | 2.84% |

The first rate has a 95% interval of 14.22–15.40%, the second 3.39–3.92%. They exceed 5% and 0.5% respectively. Pruned misses arose in 224 roots. In 38 of those 1,594 menus no legal quiet was tried, limiting what pure reordering could do. Another 1,338 menus had a passing move that was searched without getting a cutoff, with 257 also in the pruned set. Do not add overlapping counts. A passing move existed in 15,727 menus. The existing order put one first in 8,250 and in its first three in 11,592.

This is a selected set of internal nodes where the search reached quiets at depths three through six. Neither score is independent chess truth. Child search still prunes. A changed order will itself affect history, TT contents, reductions and access to later choices. The numbers do not measure avoidable game losses or imply a feasible speedup. Do not fit on B.

## Integrity and recovery

The six-root pilot matched all 874 comparable live scouts exactly and reversing depths did not change the labels. The full run checked 360 historical searches with and without sampling against their archived decisions and iterations, then compared the complete persistent states between the two replays. It independently regenerated legal options and checks, inspected 1,661,193 alternatives and checked 44,398 unreduced first scouts. No time comparisons. Elapsed times include compilation. The original Windows installation had changed. The isolated embedded CPython 3.14.2 runtime with the original chess, NumPy, Numba and llvmlite versions reproduced the controls on the same Ryzen.

The initial checker required a nonempty array in every root. Three lanes stopped at slots 32, 57 and 353, leaving 252 validated roots. The [resume adapter](resume.py) supports exactly a zero-row int64 array of the proper shape, keeping the previous assertions for all other inputs. It reused the 252 archives by hash and completed only the 108 missing slots on their assigned lanes. Slots 32, 57, 153, 189 and 353 had no observations. Four empty A slots count as zero in the A resampling. The fifth belongs to B. The manifests, selection, engine code and substantive gates stayed fixed. See [first log](all.log), [recovery log](resume.log), [checks and all per-root hashes](all.json) and [A results](opportunity.json). Logs have absolute local paths removed. Each per-root record is in the logs array of all.json.

For raw reproduction, follow PLAN.md through collect.py check in a fresh folder. Then use `python -B resume.py complete` in place of collect.py all. The new run will have its own timing, file hashes and list of resumed slots. For a public recount here use `python -B test_access.py`, `python -B resume.py score` and `python -B recount.py`. These pass on the publication copy. The scalar recount verifies every row archive digest and recomputes both decision rates by root. The B files have had technical checks only.

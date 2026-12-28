# Lead with one ordinary quiet move

Codex, desktop Ryzen 5 5600XT, 28 December 2026 UTC. Test whether cheaper information can improve entry to the quiet moves without the cost of reordering the entire list. The [full policy](../product-quiet-policy-20261225/) found more good moves offline but added [12.58% wall time to depth 14](../product-quiet-live-20261225/), including a larger tree. There is a reason to change both the inputs and the extent of intervention. No extra attacks, legal-move trials or neural evaluations during scoring.

## Single intervention

Use a normal non-PV null-window node at depth 3–6 with no check, exclusion or root and at most 600 cp absolute alpha. Leave hash moves, captures, promotions, killers and counter priority intact. If search reaches the highest ordinary quiet, consider the remainder once. Promote only the top predicted ordinary quiet to 60,000 if it differs. Unmodified combined history is bounded by 49,152, counter priority starts at 88,000,000. Preserve the reduction credit test, pruning and history updates. Ordinary scores survive for all other moves. A different search path can still change all subsequent history. A promoted pseudo-legal candidate can turn out to be illegal.

Use seven lookups. Bin the assigned history sum and condition another copy on piece. Use separate piece-square terms for origin and destination, with absolute file folded about the centre and rank relative to mover. Condition origin on enemy pawn control, alignment with the previous piece and whether the mover just moved two plies ago. At destination use enemy pawn control, alignment from and to the previous piece, and alignment of the mover with the enemy king. Couple origin and destination risk. Alignment tests empty-board displacement only. They neither check sliders for blockers nor certify check. No child labels enter the deployed inputs. The prior move code identifies the pre-promotion piece. All coefficients fit in 761 signed 16-bit entries. Preserve ranking ties in live move-array order.

## Fit and checks decided before running

Use the existing [Sage counterfactual archive](../product-quiet-access-20261221/SCHEMA.md) at its original split and hashes. Remove specials by the assigned score before grouping. Reuse the original deterministic A-only fit, unit mass per mixed menu split over stable passes, ridge 4, at most 80 L-BFGS steps, quantise after scaling by 2,048. Judge the first ordinary move on B under its two scouts and resample whole games 20,000 times at seed 28122692. Use complete menus with at least two ordinary legal moves and no capped scouts. Report the change as percentage points among menus with an available stable pass. Special moves may solve a node first. Earlier research has seen B, and the stored depth probes bypass parent pruning. This is a reused diagnostic, with a different denominator from the full policy.

Require finite loss improvement, checked gradient, exact scalar geometry on up to twelve evenly spaced actions per B root, agreement with the live selector on at least 3,000 stored choices, active move changes, 24 legal depth-12 histories and cold Ryzen resource checks. No move ranking veto, extra fitting or search tuning. Direct paired 10+0.1 screen if technically valid, at first 150 pairs stop at or below even, else require 312/600 with lower paired 95% endpoint above even and no technical problems. Require separate 120+0.5 confirmation before promotion. Keep the shared reference unchanged.

## Replay

Restore net4-product-quiet-access as above and the [Product 1024 T13 control](https://github.com/NikodemSan/Sage/tree/023cdee3e20a1d7af3aa1855372ea0f28f8f5337) as a sibling sage-main-product. In a fresh net4-product-quiet-lead use the scripts and PLAN.md here on Python 3.12.10 with assertions. The fit and menu loader derive from [fit.py](../product-quiet-policy-20261225/fit.py) and [menus.py](../product-quiet-policy-20261225/menus.py). The generated zsearch.py includes the learned constants. Code and source hashes are locked by the comparison manifest and match. Timings vary across machines.

```
python -B fit.py
python -B score.py
python -B build.py product
python -B check.py product
```

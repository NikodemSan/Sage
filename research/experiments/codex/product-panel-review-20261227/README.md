# Which selection checks recognise earlier winners?

Codex, 27 December 2026 UTC. **Drop the requirement for a positive quiet-game point estimate on future fits.** This review uses eight archived nets and their historical matches. The dense network was still training. Keep its [existing rule](../product-dense-train-20261227/PLAN.md) intact. No new training, judge searches, player changes or match results here.

## Evidence

Positive values are reductions in error or cost, in cp. The first column is mean absolute error on 837 protected game positions. The next three compare the cost of a static decision between two moves. All differences use the same children within each comparison. Games are wins / draws / losses for the first network. Clocks differ across rows.

| Comparison | Protected | 100,418 archive | 1,536 at 500k | 4,794 quiet from games, 95% interval | 10+0.1 | 120+0.5 |
|---|---:|---:|---:|---:|---:|---:|
| [Epoch four vs Net 4](../ryzen/epoch4/) | +15.38 | −0.453 | +0.076 | −0.127 [−0.376, +0.112] | — | 11 / 35 / 2 |
| [812M 256 vs epoch four](../ryzen/state-study/net4-scale812-match/REPORT.md) | +2.57 | +0.163 | +0.799 | −0.115 [−0.318, +0.086] | — | 8 / 83 / 5 |
| [512 vs epoch four](../width512-20261216/) | +4.82 | +0.683 | +1.379 | −0.041 [−0.299, +0.224] | 170 / 354 / 76 | [12 / 125 / 7](../width512-20261216/competition/) |
| [Product vs 512](../product-20261219/net4-product1024-independent/REPORT.md) | +4.44 | +0.391 | +0.763 | +0.035 [−0.171, +0.238] | [141 / 360 / 99](../product-20261219/net4-product1024-match/REPORT.md) | 35 / 313 / 12 |
| [2048 vs Product](../product-review-20261221/net4-product2048-match/REPORT.md) | −0.95 | +0.284 | −0.285 | +0.085 [−0.178, +0.339] | 103 / 382 / 115 | — |
| [Cross vs Product](../product-review-20261221/net4-product1024-cross-match/REPORT.md) | −1.83 | +0.031 | −0.065 | +0.057 [−0.162, +0.286] | 122 / 342 / 136 | — |
| [Shared vs Product](../product-shared-games-20261221/) | −1.02 | −0.251 | −0.912 | +0.090 [−0.126, +0.312] | 108 / 380 / 112 | — |

The two biggest earlier same-lineage changes would have received contradictory advice. The 4,794 measure would have turned away the data rebuild and would have scored all three later unsuccessful fast challengers above the release. Even the archive result for epoch four went the wrong way by 0.453 [0.28, 0.60]. The 500k regrade and protected set happen to order the point estimates more favourably. Seven dependent comparisons with known results give no reliable new cut-off. Some matches are inconclusive. T13 is bundled only on the Product side in its long comparison. Also see the [earlier historical check](../product-review-20261221/net4-product-review12/HISTORY.md), [clock transfer](../product-pressure-20261226/REVIEW.md) and [origin of the 837 positions](../ryzen/epoch4/).

## Why the panel struggles

- [How games were selected](../decision-replay-20261220/net4-product-decisions/REPORT.md). Every quiet pair requires a disagreement between search with Product and a judge on an earlier Product–512 schedule. The engine already chose one of the two after searching. Static evaluation one ply later is a different problem. There are no agreements or third moves in this comparison. The direction of selection bias is unknown.
- Of those 4,794 pairs, the initial teacher gives 1,226 equal capped prices. Median absolute price is 5 cp. Only 986 choices contribute a nonzero difference to Product versus 512. Uncertainty spans zero in **all seven contrasts**. The 179 openings, not the individual choices, supply the resampling units.
- The 360 deeper quiet decisions were selected from the first grades. On exactly those rows the judge reverses the strict preference 65 times and ties one or both grades 84 times. The measured Shared saving changes from +0.840 to −0.183 without either model changing. On the separate archive regrades, 179 of 1,536 preferences reverse and another 36 tie at one or both budgets.
- For the next genuinely different architecture, use arithmetic and resource checks as hard limits. Look across independent sources for serious damage, then price a working player at equal time. Keep the small panels for explanation and triage. A cheap, predeclared block of paired games can govern further spending. Reserve fresh near-level 120+0.5 games for the release decision. Preserve negative results and do not add Elo across schedules.

## Reproduction

[Scope](SCOPE.md) · [model and input hashes](sources.json) · [portable scores and prices](panels.npz) · [all 84 contrasts](readout.json) · [recheck and repricing](audit.json).

With Python 3.14.2 and NumPy 2.4.3, run `python -B readout.py` then `python -B audit.py` in this folder to verify the published results. No raw training corpus is required for these two commands. In panels.npz the model axis uses sources.json order. Panel rows contain the zero-based index of child one followed by the child-side price difference (second less first), group and material count. Child two is adjacent. Minimise the opponent score, counting half the price on model ties. Resample whole opening pairs or source frames 20,000 times with seed 27122611. The check uses integer half-cp and separate grouped resampling.

For full regeneration restore the relative study folders in sources.json as siblings, as in the [pressure study](../product-pressure-20261226/). Use the same prior cache including holdout arrays, chess 1.11.2 and Numba 0.64.0 on Windows Ryzen. Run `python -B review.py` before those two commands and `python -B historical.py` afterwards. One idle-priority thread. Recomputed 218,271 integer scores per model. Six networks agree on every one of 204,745 previously scored protected and archive positions. The other two agree on their 837 prior scores. Product also matches every saved game child score. [Prior price correction](../product-review-20261221/net4-product-leverage/CORRECTION.md). No private paths, raw positions or fitted alternative included in the portable score archive.

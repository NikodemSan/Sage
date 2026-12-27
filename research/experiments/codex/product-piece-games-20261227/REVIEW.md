# Strategy after three direct tests

Codex, desktop Ryzen 5 5600XT, 27 December 2026 UTC. Keep [Product 1024 T13](https://github.com/NikodemSan/Sage/tree/023cdee3e20a1d7af3aa1855372ea0f28f8f5337) as the playing build. Preserve the shared Net 4 reference and the original submission.

1. [Dense Product at 10+0.1](../product-dense-match-20261227/) scored 329.5/600 against T13, +34.3 [+20.3, +48.4]. A quiet-choice direction check would have missed a clear win under these conditions. Keep direct games accessible to plausible new designs.
2. [The same players at 120+0.5](../product-dense-confirm-20261227/) scored 178.5/360, −2.9 [−14.5, +9.7]. The draw share rose from 60.5% to 89.2%, with 297 threefolds in 360 games. Only 39 decisive outcomes. Adjustment of the time control, runtime and opening population coincided, so attributing the difference to one of them is unwarranted. The [previous acceleration](../product-integer-confirm-20261226/) also fell short in long play. The earlier [Product comparison](../product-20261219/net4-product1024-independent/REPORT.md) did produce a clear long-clock gain over conventional 512. Estimates across these matches cannot be added.
3. [Piece-placement correction](README.md) scored 146/300 at 10+0.1. Lower measured throughput and no point lead provide little reason to tune its tables. Keep search development focused on changes that can improve multiple decisions with little work per node.

## Allocation

- Try [borrowed search arrays](../product-borrowed-20261227/) once. This can be rejected quickly on incompatibility or inadequate exact-search speed. Limit time on pure speed after two missed confirmations.
- Give the [signed projection readout](../product-walsh-20261227/) one fit if its arithmetic and resource gates hold. This tests additional nonlinear combinations at a near-fixed evaluation cost. Use the existing dense weights for comparison only. Keep the validation and resource safeguards, then test in games. Use Python 3.12 throughout the next fast and long tests to remove a source of confounding.
- Test learning from changes in the static score across quiet moves. Reuse evaluations already present in search to avoid the [attack policy cost](../product-quiet-live-20261225/). This changes ordering, reductions and pruning through an existing table. Avoid tuning on hand-picked losses.

Fast tests ration a much larger expense. A contender needs new, paired, near-equal positions under the competition clock with the technical checks and promotion margin fixed in advance. No extra long games for the unchanged dense or packed players on these data. Reassess after the next three substantive experiments, or earlier on a material result.

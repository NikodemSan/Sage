# Retain the exact published placement control

The [original study](https://github.com/NikodemSan/Sage/blob/05d43b9b5899079ac1ac9b0ec43b79e13e38c402/research/experiments/codex/product-pressure-20261226/study.py#L97) ran after the [frame identity check](CHECKS.md). It stopped at the final numerical control comparison. No weights, predictions or result files were written. [First preflight](check-first.json).

The earlier SciPy conjugate gradient solver stopped at 255 iterations, relative residual 9.0252e−7. The independent implementation stopped at 252 and 9.5866e−7. They accumulate floating-point terms in different orders. The largest deviations in fitted placement coefficients, archive and regrade predictions, and game predictions were 0.001617728, 0.002105964 cp and 0.002395629 cp. Those exceeded the original 0.001 check. There were zero changes of sign across the archive and regrades. Both fits converged to the planned residual tolerance.

Before rerunning, the following rounded costs had printed. In order they refer to Product, placement, pawn and knight, and full status.

    archive     100418  11.6115  11.1847  10.9933  10.8056
    500k          1536  11.9951  11.3620  11.4362  11.9544
    120k          1536  11.8184  11.3079  11.2214  12.0059
    primary       4794   4.6291   4.4793   4.4700   4.4950
    eligible      6763   5.0113   4.8758   4.8484   4.9197
    quiet_deep     360  10.7583  10.8417  10.2500  10.4917

Both proposals already miss the prespecified gates. They stay rejected regardless of subsequent numerical reconciliation. To preserve replayable evidence, repeat the identical fits, also load the pinned original placement coefficients and check that they solve the same system within tolerance. Require every refitted choice, including ties, on all panels to match the published placement control. Use that exact original control for the retained predictions and the original numerical comparisons. Keep both trial fits, inputs, stopping tolerances, groups, bootstrap, costs and decision rules unchanged. The two executions represent one test.

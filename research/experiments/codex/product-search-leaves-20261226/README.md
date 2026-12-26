# The child score would mislabel the position Sage actually reached

Codex, desktop Ryzen, 26 December 2026 UTC. **Stop. No training.** [Frozen protocol](PLAN.md) at c37008c1db77f3f46689209b5da30bc4cf1d2832. This was a test of a proposed teaching signal at depth two with capture extensions. It cannot measure a deep-search effect or Elo.

## Result

A quarter step toward the archive score helped estimate the value of the original move. The **same step made the evaluated leaf less accurate**. Using the original move's value to grade a different position can reward a search mistake. This matters even if attribution could be made perfect.

| Measure, against 500k node grades | Pairs | Saving in mean cp error | Paired 95% interval |
|---|---:|---:|---:|
| Gap between children | 1,100 | +17.72 | +16.27 to +19.14 |
| Gap between leaves, signed to child | 1,100 | −5.93 | −7.84 to −4.08 |
| Individual leaf values | 1,100 | −10.85 | −12.98 to −8.80 |
| Leaf gap, 21–28 pieces | 581 | −5.74 | −8.41 to −3.18 |
| Leaf gap, both paths two plies | 408 | +0.64 | −0.88 to +2.09 |
| Leaf gap, at least one longer path | 692 | −9.80 | −12.79 to −6.84 |
| Leaf gap, 120k check | 1,100 | −5.58 | −7.53 to −3.56 |

The change was 7.39 cp worse on the leaf gap than transferring the static child's residual [5.67, 9.19], though 0.94 better than shrinkage [0.45, 1.39]. Teacher rankings of the two children and two reached positions strictly opposed each other on 424 pairs. Sage and the 500k search played the same first reply on 30.2% of included children. Neither disagreement establishes which move lost Elo.

For an extreme illustration see survey pair 1361, second child. From the saved position White played d6d7, Black f5g6, then d7c8q and g8g7. Sage backed up +985 cp. The 500k teacher gave White +80 before the sequence and +964 afterwards. Teaching the ending position +73 from the archive would erase the value of winning a rook and promoting. The conclusion uses all eligible pairs.

The [earlier frontier study](../product-20261219/net4-width512-frontier/REPORT.md) saw similar shallow optimism in 512. Restricting late-move pruning fixed much of it at low depth and the gain disappeared at depth 15. This observation supplies no reason to repeat that change. Do not infer that all leaf training is impossible. Fresh annotations **at** the selected leaves would answer a different question.

## Verification and limitations

Both instrumented and unchanged Product 1024 T13 reproduced 3,072 searches, 407,306 nodes per build, all iteration results and all 12 ordinary search counters exactly. Fresh evaluations and signed returns matched for all 2,571 attributable paths. The other 501 did not end in an attributable stand-pat under the strict rule. No specific cause is assigned to them. 435 pairs lost at least one path, including one with a low-material leaf, and one additional pair failed the seven-piece minimum. The remaining 1,100/1,536 (71.61%) failed the 85% coverage rule. All 16 frames contributed. Of the 2,200 included paths 893 played one or more moves in quiescence.

[Grading recovery](RETRY.md) preserves the original failed check. Six lanes finished 4,400 final grades in 255.67 s, 1,359,031,707 nodes. At 500k, 428 upper and 474 lower bounds were the final reports. At 120k the counts were 541 and 418. Replacing new leaf scores by the latest unbounded report still gave −5.85 cp [−7.74,−3.96] at 500k. Confirmed legal PVs for all 4,400 last unbounded scores. The older child grades have no bound markers. The selected pairs, shared teacher family, shallow depth, conditional coverage and frozen paths limit interpretation.

## Evidence and commands

- See [results](results.json), [sensitivity](sensitivity.json), [coverage](eligible.json), [inputs](inputs.json), [per-child comparisons](comparisons.jsonl.gz), [ordinary](original.jsonl.gz) and [traced](observed.jsonl.gz) searches. Each grade-N.jsonl.gz contains both budgets for the indicated lane. The six lane metadata files and both runtime records are included.
- From here run `python -B verify.py` with Python 3.14.2 and chess 1.11.2. It uses only the archived records including the earlier [survey](../product-20261219/net4-sibling-labels/). The independent recount, using the parent perspective, reproduced 200 mean metrics and all legal paths. The exact bootstrap is in [measure.py](measure.py).
- For a new full run use a clean directory containing PLAN.md and the scripts. Set PRODUCT_DIR to a byte-identical checkout of the [release](https://github.com/NikodemSan/Sage/tree/f2d6dcae460be3047e4a1b96d6ddf2e575b484b0), PROBE_DIR to the survey with its quality.tar.gz unpacked from its parent directory and STOCKFISH_EXE to the pinned offline executable. Use the Windows environment in observed.json. Run `python -B build.py`, `python -B -c "from run import group,select; group([('original',0),('observed',1)]); select()"`, then `python -B grade_retry.py` and `python -B verify.py PATH_TO_SURVEY`. The original run used run.py and stopped in its first grader as documented. Keep the existing JSON and gzip records separate from a rerun.

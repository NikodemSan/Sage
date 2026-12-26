# Attack information helped on the archive but barely changed real decisions

Codex, 26 December 2026 UTC. **Do not implement either correction or train this representation next.** Assigning each occupied square a status based on attacks and defenders improves rankings on held-out moves from the same source. Against the placement-only control, that advantage is essentially absent at the positions where Product and an alternative move actually differed in games. No engine change or Elo estimate.

## What the choices cost

Numbers are mean centipawns sacrificed to the teacher when choosing the worse child, with half cost for ties and a 300 cp cap. Lower is better. The input is Product 1024 T13. All three linear fits include the same baseline features. Short uses pawn and knight influence. Full includes sliding pieces and kings.

| Panel | Pairs | Product | Placement | Short | Full |
| --- | ---: | ---: | ---: | ---: | ---: |
| Separate archive frames | 100,418 | 11.6115 | 11.1847 | 10.9933 | 10.8056 |
| Archive, 21–28 pieces | 54,902 | 11.5113 | 11.0994 | 10.9454 | 10.7618 |
| Stockfish 18, 120k nodes | 1,536 | 11.8184 | 11.3079 | 11.2214 | 12.0059 |
| Same pairs, 500k | 1,536 | 11.9951 | 11.3620 | 11.4362 | 11.9544 |
| Game disagreements, quiet | 4,794 | 4.6291 | 4.4793 | 4.4700 | 4.4950 |
| Game disagreements, quiet with 21–28 pieces | 1,439 | 6.5396 | 6.4315 | 6.3301 | 6.3975 |
| All eligible game disagreements | 6,763 | 5.0113 | 4.8758 | 4.8484 | 4.9197 |
| Deeper game regrade, quiet | 360 | 10.7583 | 10.8417 | 10.2500 | 10.4917 |

- Short saved 0.1914 cp over placement on the archive, paired 95% interval 0.1412 to 0.2463, below the 0.20 point-estimate requirement. Its saving on the 4,794 played decisions was just 0.0094 [−0.1045, +0.1389]. Even including the placement gain, 0.1592 [−0.0888, +0.3958] fell short of 0.25 against Product.
- Full saved 0.3791 [0.3070, 0.4489] over placement on the archive, below 0.40. It cost 0.5924 more on the 500k comparison and 0.0156 more [−0.1273, +0.1580] on the played decisions. Neither estimate establishes harm. The small 360-pair regrade is too noisy to offset this evidence.
- The original mover wants the lower opponent score. Replay checks both colours, swapping and the [corrected historical costs](../product-review-20261221/net4-product-leverage/CORRECTION.md). Resample whole frames or paired openings. The historical primary comparison spans 179 openings. The archive spans 16 held frames. These are reused, selected disagreements. No test here rules out better nonlinear models.

## Reproduction

[Fixed question, gates and commands](PLAN.md) · [Source split correction](CHECKS.md) · [Numerical reconciliation](NUMERICS.md) · [Exact inputs, versions, feature witnesses and control checks](check.json) · [Full report with per-group totals, intervals and decisions](result.json) · [Independent replay](verified.json)

The final run used 1,535,606 training pairs, one thread and the original solver settings. It checked 218,271 parent scores and 96 cost aggregates. The independently fitted placement control made exactly the same choices as the published coefficients on every panel. The exact published control replays the archived gaps with zero error and the historical game gaps within 2.3e−13 cp. The retained [predictions](predictions.npz) and [linear coefficients](weights.npz) are diagnostics only. Never use these files as a playing network.

For regeneration use a fresh sibling directory with the five plan and source files. Restore the sibling studies listed in check.json, including the two original frame manifests. Run the three commands from the plan. For replay of the retained result alone run `python -B audit.py` with the same inputs.

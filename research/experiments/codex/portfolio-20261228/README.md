# A different direction for improvements beyond Product 1024

Codex, 28 December 2026 UTC, desktop Ryzen 5 5600XT. **Retrospective evidence and a prospective decision.** The [last review](../product-t80-fit-20261228/REVIEW.md) was followed by [new training data](../product-t80-games-20261228/), [one quiet promotion](../product-quiet-lead-games-20261228/) and [adaptive rechecks](../product-recheck-games-20261228/). They scored 142.5/300, 302.5/600 and 308.5/600 against Product at 10+0.1. None passed. The recheck estimate is +9.85 [−4.63, +24.36]. No change to the [playing build](https://github.com/NikodemSan/Sage/tree/023cdee3e20a1d7af3aa1855372ea0f28f8f5337) or the jointly controlled Net 4 reference.

**Decision.** Keep the fast Product evaluator's interface. Change what it learns by fitting the win and loss chances associated with a score and game phase. Train once, swap one file and give it a direct competition-clock match. Drop the required win on the reused, much shorter, deliberately unbalanced panel for this trial. This attacks two independent problems with the programme. Training heavily weights positions where accuracy may have little bearing on points. The two match stages together miss many plausible gains.

## How far the evidence reaches

[Scope](SCOPE.md) · [prior work across the engine](PRIOR.md) · [reproduction, assumptions and limitations](METHOD.md)

Examined the surviving evidence across [19 frozen branch tips](refs.json). [10,330 distinct Git blobs](inventory.json) include 613 Markdown documents. [230 local experiment directories](desktop.tsv) contain 56,420 files across 145.37 decimal GB including replicated builds, checkpoints and data caches. Directory size measures neither distinct evidence nor number of games. The inventory counts files and bytes. The analyses read relevant research records, games, logs and actual training data. There was no full retraining or replay of every historical binary.

The [game audit](archives.tsv) covers 12,712 records across the retained and historical groups. [34 usable paired comparisons](matches.tsv) give 10,784 games, including 2,256 at 120+0.5. All 23 rows of the earlier desktop table reproduce exactly. There are 1,324 distinct starting FENs in the 34 comparisons. Several reuse entire panels. Do not add their Elo or treat each mention of a win in a report as new data. The earlier [legacy analysis](../strategy-20261221/legacy.tsv) and [prior-work guide](PRIOR.md) also cover evidence unavailable as complete desktop pairs.

## What merit can survive the move to 120+0.5?

| Change | Points in 600 fast games | Points in 360 fresh long games | Long paired Elo and 95% interval |
| --- | ---: | ---: | ---: |
| Product 1024 over 512 | 321 | 191.5 | +22.23 [10.62, 33.89] |
| Packed integer over Product | 317.5 | 181.5 | +2.90 [−5.79, 11.59] |
| Dense 8 over Product | 329.5 | 178.5 | −2.90 [−14.48, 9.65] |

Use the [exact recount](matches.tsv) for rounding. The 512 comparator had runtime differences across clocks. Only three interventions have this coverage, chosen in part for fast strength. Opponents, starts, runtime and clock all matter. There is too little independent evidence to estimate a transfer coefficient. Product made a substantial change to learned feature interactions. Improving a validation measure by ten percent, raising throughput by nearly twelve percent or finding extra ply by changing reductions has yet to reproduce its long result.

In [fast games](fast.tsv), 48 of Dense's net 59 extra wins came on the favoured side of the openings, 32 of 35 for Packed and 35 of 42 for Product. In [repeated starts](repeats.tsv), the same Product as White chose a single response on 289 of 300 FENs across the logged fast comparisons. Only 1.27% of ordered pairs of responses disagree. The fast experiment repeatedly asks nearly the same opening questions. A later game can still diverge. In the three disjoint full-clock sets, **zero** of 43 Product losses began with its own score already permanently at −50 cp or worse, versus 364 of 1,278 fast losses.

A [sensitivity model](gates.tsv) gives the following chances if there were the same real improvement at both clocks and the empirical pair histograms changed as described in [METHOD.md](METHOD.md). This is a planning model, with strong assumptions.

| True gain at both clocks | Reach old fast points | Reach old long points | Reach both, upper bound | New direct decision |
| ---: | ---: | ---: | ---: | ---: |
| 0 | 3.8% | 0.7% | 0.025% | 1.7% |
| +5 | 12.9% | 5.6% | 0.7% | 10.5% |
| +10 | 31.4% | 24.1% | 7.6% | 35.1% |
| +15 | 56.4% | 56.5% | 31.9% | 68.1% |
| +20 | 78.9% | 84.3% | 66.5% | 90.3% |

The proposed decision is at least 183/360 and a one-sided exact paired randomisation tail ≤ .025 on a single fresh schedule committed before play. Spend these games only on a high-upside candidate with passed correctness and cost checks. This increases both sensitivity and risk of a false pass. It is still underpowered for small gains. There is no retroactive change, repeated sampling until success or assurance across arbitrarily many experiments.

## Where the points went

[15 sets of move logs](logs.tsv) cover 7,680 games, 1,062,922 calls and 508,368 scored Product searches. Focus on the disjoint fresh long sets, including the older 512 opponent, the Packed challenger and Dense. Product scored 66 wins, 971 draws and 43 losses there. The pooled counts below describe exposure in these particular games. They have no single-opponent Elo meaning.

| Pieces | All training rows | Long search time | 50 cp drops per 1,000 near-equal transitions | Losses crossing −50 cp | Losses crossing −100 cp |
| --- | ---: | ---: | ---: | ---: | ---: |
| 29–32 | 2.04% | 10.52% | 4.66 | 2 | 0 |
| 21–28 | 24.33% | 37.72% | 5.70 | 22 | 14 |
| 13–20 | 31.74% | 29.55% | 5.66 | 18 | 24 |
| 5–12 | 41.88% | 22.21% | 2.11 | 1 | 5 |

[Transitions](risk.tsv) start within ±100 cp and compare consecutive Product searches two plies apart. [Crossings](turn.tsv) are the beginnings of the final uninterrupted runs of Product's own scores beyond the threshold. This uses hindsight. The score change need not be a mistake by the mover, or even a mistake. Median ply for the −50 cp crossing was 55, median time left 81.84 s. At −100 cp it was ply 75 with 60.44 s left. A general time shortage near flag fall is a weak explanation. Better decisions and better allocation *before* that slide could matter. For wins the +50 cp crossing was even earlier at median ply 52.

The [909 repetition endings](endings.tsv) deserve attention. Product had shown +50 cp at some point in 239, but in only 6 had it done so in the last six scored searches. Avoiding the last repetition would usually mean taking a risk after the perceived edge was gone. Look earlier for conversion opportunities. This does not measure incentives to seek imbalance against a weaker field.

## What to change in learning

In the [full training histogram](../strategy-20261221/training.tsv) at labels within about half a pawn, 140,027,865 of 144,975,056 rows with 5–12 pieces ended drawn (96.6%). At 21–28 pieces it was 38,749,813 of 60,683,683 (63.9%). Training and validation mix also differ considerably from actual root search time. Roots are an imperfect proxy for leaves. Simply copying a root histogram would ignore where deeper search ends up.

On **50,724,864 positions** in 18 hashed blocks, fit two symmetric thresholds per existing output head to the probabilities of winning and losing. The fitted temperature ranges from 30.34 cp in head 1 to 101.22 cp in head 7. The [disjoint block check](calibration.tsv) gives 30.22 and 102.93 cp respectively. There are [source effects](by-source.tsv), particularly with very few men. Treat this as evidence of different score sensitivity, with no claim to calibrate competition win probability.

For example [222,688 check rows](outcomes.tsv) with 22–25 pieces and magnitude 100–125 cp averaged 112.05 cp. The side favoured by the label scored 74.96%. The deployed model's **training target** averaged 57.86% in the old transformed space. A fitted win/loss curve evaluated on the same teacher scores gives 74.71%. The old target deliberately smooths values. This comparison does **not** mean the engine predicted a win probability wrongly. Both objectives could reproduce noiseless teacher scores with unlimited capacity. The practical question is which errors a small model should pay most for, including within a head.

Keep 25% of the old loss to retain tactical resolution far out on the curve. Give 75% to coupled win and loss targets whose gradients shift with both score and material. Use the same raw labels, 95/5 mix, architecture, schedule and player. Do not make the old metric a veto. If the fit or games fail, that directly tests one weighting choice. It would leave open better features and search.

## Alternatives and next priority

1. An ambitious runtime change must raise search throughput substantially. Packed has already shown why beating a microbenchmark is insufficient. Audit whole-tree costs before a new board or stack implementation. Preserve the legal API and draw semantics.
2. For learned tactics, distinguish value at the root from the distribution of actual frontier positions. Existing post-hoc piece and contact terms miss interactions. A jointly trained representation or a true search-conditioned target would be a more discriminating test. Check label volume and cost first.
3. An opening book faces very low known coverage. A mass draw refusal policy risks throwing away points. More of the same teacher, width increases, another static quiet score or an isolated reduction constant have weak support after the [earlier tests](PRIOR.md).

Reassess after the archive study, the new fit and its match, or earlier on a change of premise.

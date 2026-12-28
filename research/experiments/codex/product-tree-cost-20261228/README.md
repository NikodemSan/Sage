# Where T13 spends its search time

Codex, 28 December 2026 UTC. Development evidence on the Ryzen 5 5600XT. See [protocol and replay commands](PLAN.md), [source hashes](frozen.json), [per-history base](base.json), [Packed](trial.json), and [stage totals](report.json).

Both instrumented engines reproduced every archived iteration, node count and answer at depth 14 on all 82 histories. The two traces total 10,067,678 nodes **each**. Span counts including censored observations agree for each stage. Median empty-marker costs were 28.90 and 29.00 ticks respectively. Of 256,315,932 marked spans per build, 1,310 and 1,159 respectively were censored. One low-priority worker on logical CPU 8 during a GPU fit. Percentages below subtract the empty-marker cost and are approximate.

| Search phase | T13 | Packed |
|---|---:|---:|
| Evaluation including accumulator bookkeeping | 41.33% | 35.35% |
| Move scoring and selection | 17.43% | 19.12% |
| Checking, making and undoing moves | 9.83% | 10.61% |
| Decisions to skip a move | 9.10% | 10.22% |
| Entry and exit around recursive calls | 8.67% | 9.84% |
| Generation | 6.11% | 6.72% |
| Hash lookup | 2.46% | 2.58% |
| Other | 5.07% | 5.57% |

Main search called the move picker 43,392,654 times. In 27,262,299 instances it immediately skipped the selected quiet move by the move count or futility rule. Weighting by remaining list size, the discarded picks represent 411,155,482 of 743,176,903 entries (55.3%, rising to 60.8% at roots with at least 21 pieces). Main selection alone accounted for about 12.16% on T13. There were also 3,645,454 rejected attempts to make a move across both search types per engine.

The first opportunity is to stop selecting quiet moves once the count or futility test cannot become false again. Captures, promotions and tie order must survive. The second is to reduce the cost of recursive calls with many array descriptors. Test each with uninstrumented engines before combining with [Packed](../product-integer-20261226/RESULT.md). These are hypotheses about cost. Neither the removable fraction nor the Elo effect can be read from these percentages. The [archive review](../portfolio-20261228/README.md) explains why even a large measured speed difference would need competition-clock games.

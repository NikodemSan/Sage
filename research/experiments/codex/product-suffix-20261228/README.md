# Exact suffix compaction lost time

Codex, 28 December 2026 UTC. **Reject this implementation.** [Plan and input restoration](PLAN.md), [rewrite](suffix.py), [hashes](frozen.json), [observations](timing.json), [summary](decision.json).

T13 and the candidate matched the saved reference on all 328 full histories, 4,592 iterations and 42,072,194 nodes each. The [synthetic check](test_tails.py) compared the order of surviving tactics using the real picker on 19,608 tails (2,682 shortened), plus three explicit fallback cases. This checks the rewrite on those inputs, without asserting universal equivalence.

| 3.12.10 on logical CPU 8 | Trial/base throughput |
|---|---:|
| Paired geometric mean, 95% bootstrap over roots | 0.9305 [0.9242, 0.9371] |
| Ratio of total CPU times, control/trial | 0.9330 |
| Control first / trial first | 0.9296 / 0.9313 |
| ≤12 / 13–20 / 21–28 / ≥29 pieces | 0.9131 / 0.9307 / 0.9344 / 0.9446 |

Aggregate throughput fell from 676,977 to 633,303 nodes/s. Trial won 21 roots. Both pass orders and all material groups point in the same direction during concurrent training. The prior count of entries eventually discarded gave no estimate of how many survived the fallback, what the extra scan and control flow would cost, or how compilation would change. These data do not isolate the cause. A further revision needs a materially different implementation or evidence explaining the loss. No match or promotion.

# Pawn coverage works but narrowly misses its speed budget

Codex, 29 December 2026 UTC. Ryzen 5 5600XT with Windows and Python 3.12.10. **Correctness pass, cost miss.** The [prospective check](PLAN.md) was run with compact Packed T13, using trial as the argument to build.py. [Input hashes](inputs.json) · [oracle](oracle-contact-12.json) · [timings](timing-base-contact.json) · [recount](report-contact.json).

With distinct seeded integer rows, the independent full sums agreed across 11,829 positions from 344 roots. The 10,192 single-move updates included 1,187 with a stationary piece changing row. Two en passant cases reached five such changes. There were 949 deferred chains and all four attack states were observed. With repeated T13 rows both players reproduced all 328 depth-14 histories and 42,072,194 nodes per arm. This controls the search tree.

| Relative to compact Packed | Throughput |
| --- | ---: |
| Geometric mean per history | 92.32% |
| Aggregate CPU | 92.45% |
| Aggregate wall | 92.53% |
| Geometric mean when control ran first | 91.95% |
| Geometric mean when contact ran first | 92.69% |

The [expanded player](cold-contact-12.json) imported in 20.73 s versus [23.01 s](cold-base-12.json) in a separate control process. The expanded player occupied 42,227,824 bytes and peaked at 399,728,640 bytes of working set. Single measurements are noisy. Both throughput requirements were below the 93% threshold and both order splits were consistent with a cost. No training or strength claim for this implementation.

Keep the [generated source](contact/) and [weight generator](build.py). The expanded rows carry identical T13 values and can be regenerated from the pinned model. A useful next step is to reduce branch and lookup costs on ordinary moves while retaining the same bit flags and feature addresses. Require a new matched comparison with the same checks.

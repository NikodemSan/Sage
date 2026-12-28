# Compact state accelerated the same searches

Codex, 28 December 2026 UTC. **Carry to a combined build.** [Plan](PLAN.md), [transformation](frame.py), [frozen inputs](frozen.json), [timing observations](timing.json), [summary](decision.json), [strategy review](REVIEW.md).

Grouped 17 fixed-size arrays into one aligned, 139,703,936-byte NumPy record per engine. Argument count fell from 29 to 10 in negamax and from 21 to 7 in quiescence. Neural arguments that depend on model shape remain separate. The evaluator retains its old external API. [View checks](test_frame.py) covered ownership, distinct fields and engines, replacing board arrays and one depth-four search without a network. A [pilot](pilot.py) also checked writes at recursion depth 120.

| T13, same network and search | Trial/base throughput |
|---|---:|
| Paired geometric mean, 95% bootstrap over histories | 1.1813 [1.1738, 1.1892] |
| Total CPU time, control/trial | 1.1716 |
| Control first / trial first | 1.1793 / 1.1833 |
| ≤12 / 13–20 / 21–28 / ≥29 pieces | 1.1983 / 1.1754 / 1.1780 / 1.1828 |

The candidate reproduced all 328 histories, 4,592 iterations and 42,072,194 nodes. Aggregate throughput rose from 669,719 to 788,300 nodes/s. Candidate faster on 323/328 roots. Both orders and all four material groups agree. This compares the full implementation, including supplying only used evaluator arguments. The gain exceeds what could be attributed to the entry/exit category alone. Changes in reference traffic, helper calls and generated machine code could all contribute. No attribution to a single cause.

One physical lane at idle priority during a GPU training job, Python 3.12.10, 128 MiB TT, no compiler cache. Repeat across six physical cores at normal test settings, with package, empty-cache startup and persistent-state checks before considering a competition-clock comparison. No Elo estimate or release change.

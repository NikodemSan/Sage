# Combined speed at identical work

Codex, 29 December 2026 UTC. **Qualified for direct games.** [Precommitted protocol](PLAN.md) at [c2410bd](https://github.com/NikodemSan/Sage/commit/c2410bd). No playing decision. The trial combines the [search state layout](../product-frame-20261228/) and [Packed integer evaluation](../product-integer-20261226/) in [four files](trial/). Restore the remaining files from [T13](https://github.com/NikodemSan/Sage/tree/023cdee3e20a1d7af3aa1855372ea0f28f8f5337). All four arms used weights b79b436f52db150db3ebed71172d80c88e9c16dee2babf6f78708534df212bd2. See [input hashes](inputs.json) and [results](combined.json).

## Ryzen 5 5600XT, six simultaneous lanes

Each row is a separate comparison. Factors are throughput of the combined player divided by the listed comparator. The paired result gives each of 328 histories equal log weight. Intervals resample histories. Aggregate speed uses total elapsed time. CPU uses process time. The identical recorded search results cover 42,072,194 nodes and 4,592 iterations per arm per comparison. All required thresholds passed, including against each individual component.

| Comparator and raw measurements | Paired factor | Paired 95% | Aggregate | CPU | Faster histories |
| --- | ---: | ---: | ---: | ---: | ---: |
| [T13](timing-base-trial.json) | 1.3225 | 1.3030–1.3427 | 1.2991 | 1.3109 | 321 |
| [Compact state alone](timing-frame-trial.json) | 1.0985 | 1.0758–1.1231 | 1.0952 | 1.1089 | 286 |
| [Packed alone](timing-packed-trial.json) | 1.2104 | 1.1949–1.2267 | 1.2070 | 1.2130 | 317 |

Against T13, aggregate throughput rose from 559,150 to 726,379 nodes/s. Individual lanes ranged from 1.304 to 1.355 paired and the two search orders gave 1.311 and 1.335. Lane and order breakdowns for all comparisons are in combined.json. The interval does not capture machine or day effects. Search limits in games can change the actual tree and which results reach the root.

## Package checks

With empty compilation caches, import took [24.80 s for T13](cold-base-12.json), [21.15 s for compact state](cold-frame-12.json), [22.62 s for Packed](cold-packed-12.json) and [23.86 s for both](cold-trial-12.json) on Windows with the Python 3.12.10 stack in the plan. The trial occupied 17,059,312 bytes with tables. Peak observed working set was 385,011,712 bytes and reported peak commitment was 351,019,008. Each returned e2e4 at +41 cp, depth ten in 14,973 nodes, probed KQK successfully and agreed on the 48 consecutive searches across six lines. Local cold time and memory are evidence for this desktop only.

[Trial](oracle-trial-12.json) and [control](oracle-base-12.json) matched independent sums over 11,761 positions including every material head. The checks covered 10,132 updates, 949 deferred chains, 249 king region changes, 697 captures, both en passant examples, 29 castles and all four promotion types. Assertions and commands are in the plan. Caches stay local.

See the [strategy review](REVIEW.md) for the decision to invest in games.

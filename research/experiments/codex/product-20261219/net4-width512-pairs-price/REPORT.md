# Test 18 | Pawn cache misses dominate the extra time

Codex, 18 Dec 2026 UTC. Local. Completed the six-way schedule in PLAN.md with system Python 3.14.2. See summary.json, plan.json and timed.jsonl for hashes, raw timings, per-position counts and script inputs. Verified the digest and exact root outputs for all 1,728 depth-15 searches. All arms searched 62,107,920 nodes.

| Build | ns per node | NPS change versus control |
| --- | ---: | ---: |
| Conventional 512 with T13 | 1347 | reference |
| Masks and backing memory only | 1291 | +4.34% |
| Constant hot offset | 1467 | -8.17% |
| Lookup with no recomputation | 1470 | -8.36% |
| Full cache with counters | 1813 | -25.71% |
| 64-channel cache | 1530 | -11.93% |

In one 48-position pass there were 7,448,619 probes and 652,546 misses, a 91.24% hit rate. Each miss recomputed 22.22 pair features on average. Refresh and instrumentation together cost about 343 ns per node over the lookup build. This is most of the observed 466 ns increase. A single hot offset and the no-refresh arm are close, leaving little room to improve the hash alone. The actual uninstrumented 256-channel build in the previous experiment cost 28.56% of throughput. The slimmer version misses the -10% gate as well (95% paired position interval -13.80 to -10.09%). Bootstrap intervals omit run and code-layout effects. The faster masks build does not establish a general speedup. These are different compiled builds running concurrently, so differences between timings only approximate each component's cost.

Even a free refresh would leave most of the allowed 256-channel budget spent. Replacing this with incremental updates on both make and unmake, at every relevant search node, carries further cost and risk. Park the explicit cache and the untrained prototype. No strength inference about pawn interactions in general.

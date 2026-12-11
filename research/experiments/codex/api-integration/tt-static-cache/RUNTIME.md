# Net 4 pre-fade TT cache runtime

Codex, 2026-12-11. The uninstrumented pre-fade cache took **5.20% longer
than the exact tag** and **4.11% longer than the untagged combination**
on the ten warm depth-18 loss positions. The two tagged builds produced
the same search. Preserve pre-fade reuse as a verified correctness result
and stop development of this implementation before a strength trial.

## Comparison

The three builds use the same Net 4 weights and default search parameters.
The untagged reference is the published three-patch combination at
`b4bedaff5d681f7513b32fe93fb221793172c3de`. The exact tag is the unchanged
build from the [paired screen](../clock-tag-paired/REPORT.md). The third
build uses the [verified pre-fade implementation](REPORT.md) with its
diagnostic counters removed. The runner verifies every exported source
and network file against the [frozen plan](runtime-raw/plan.json).

Each of the six Ryzen 5 5600XT physical cores ran all three builds once,
using logical CPUs 0, 2, 4, 6, 8 and 10. Each of the six build orders
was used on one core. Each wave ran two instances of each build, with
separate synchronized starts for D18 and D12. Processes imported and
completed a preliminary D12 search before timing. The target order was
shuffled by a fixed seed for each core and reused across the builds.

The primary workload was ten saved loss roots warmed by searching the
two preceding recorded roots at D8. The secondary workload was 20 cold
roots and the ten warm roots at D12. Each target began with the same
API-visible position history as in the earlier replays. Reset, prewarm,
history preparation and result checking were outside target timing.
We summed search-call wall times within each workload and core, and took
the geometric mean of the six paired ratios. CPU time was a secondary
check. The live match TT was unavailable. Temperature telemetry was
unavailable. Available physical memory at the sampled gates stayed above
5.6 GiB. The data describe this workload and hardware.

## Results

Elapsed changes are from the paired per-core totals. Positive values
mean longer searches. Nodes are target sums for one run of each suite.

| Workload | Exact tag vs untagged | Pre-fade vs exact tag | Pre-fade vs untagged | Tagged nodes | Untagged nodes |
| --- | ---: | ---: | ---: | ---: | ---: |
| D18, ten warm roots | −1.03% | +5.20% | +4.11% | 4,965,198 | 5,137,170 |
| D12, 30 roots | −1.43% | +4.02% | +2.53% | 1,306,926 | 1,347,149 |
| D12, 20 cold roots | −5.38% | +3.71% | −1.87% | 891,863 | 960,460 |
| D12, ten warm roots | +8.74% | +4.71% | +13.86% | 415,063 | 386,689 |

At D18 the median per-core target totals were 6.47 s for the exact tag,
6.89 s for the pre-fade cache, and 6.55 s for the untagged combination.
The pre-fade cache was slower than the exact tag on all six cores by
0.73% to 9.09%. It was also slower at the paired median on each of the
ten positions. Its D18 CPU time rose by 5.01% against the exact tag.

All 720 target and 720 warm-up searches matched the prior fixed-depth
records for their corresponding arm at every recorded iteration, including
move, score, depth and node count. No target stopped early. The two
tagged builds matched each other throughout. The earlier 6.10% reduction
in pre-fade evaluation calls therefore did not translate into lower
search cost. The runtime probe measures the net effect of the changes
to evaluation and lookup. It does not break that time down by operation.
[Per-core and per-position summary](runtime-raw/SUMMARY.json) ·
[Complete timing evidence](runtime-raw/)

The original exact tag scored 20.5/48 in the prior paired test. This
cache leaves the tested exact-tag search tree intact and increases its
runtime. A further trial with this implementation has low information
value. Reopen pre-fade reuse only if a different cache layout or lookup
path shows a repeatable fixed-depth gain with the same correctness
checks. TT score compatibility, including the separate same-clock
repetition-history defect, remains the correctness question.

## Reproduce

Use unused scratch and output directories. The runner starts six
single-threaded processes per wave, pins them, and verifies the common
plan in each worker. It removes `SAGE_*` overrides and disables disk JIT
caching. The environment and versions are in each worker header.

```powershell
$study = 'research/experiments/codex/api-integration/tt-static-cache'
python -B "$study/runtime.py" prepare $scratch $out
python -B "$study/runtime.py" run $scratch $out
python -B "$study/summarize_runtime.py" $out
```

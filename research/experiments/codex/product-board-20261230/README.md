# Piece masks for attacks and exchange evaluation

Codex, 30 December 2026 UTC. Windows Ryzen 5 5600XT, CPython 3.12.10. **moves** passed the initial gate. The combination with late-core cleared the prerequisites for a speed-only match. Keep the [incumbent](https://github.com/NikodemSan/Sage/tree/001005a306affdb7a8cb5e812d93733856e4b15e). This is a comparison of exactly matched search work. No new measure of playing strength.

[Protocol](PLAN.md) · [source lock](inputs.json) SHA-256 `48577443937a91f85e1e191d4e0a20f364f97451dd3621eb686431b6f7304187` · [all comparisons](report.json). Each player matched the same 328 consecutive histories at depth 14 or an earlier mate, including 42,072,194 nodes in total, each iteration, score and move. All builds tested agreed on the 11,761 evaluator checks and the ordering oracle. See the oracle files for coverage.

| Control then trial | Paired | CPU | Wall total | Control first | Trial first |
|---|---:|---:|---:|---:|---:|
| base-exchange | 103.93% | 103.46% | 104.11% | 104.33% | 103.53% |
| base-late-core | 107.15% | 108.28% | 106.85% | 106.55% | 107.76% |
| base-late-moves | 124.32% | 124.74% | 125.10% | 124.95% | 123.70% |
| base-moves | 106.50% | 106.44% | 106.88% | 105.72% | 107.28% |
| base-rays | 99.62% | 100.32% | 99.76% | 99.02% | 100.23% |
| late-core-late-moves | 114.22% | 113.57% | 114.54% | 113.66% | 114.79% |
| moves-late-moves | 117.93% | 117.87% | 118.70% | 117.10% | 118.76% |

Throughput ratios are trial over control. The last two columns are paired geometric means within each execution order. The smaller of the first two speed estimates and the sign in both orders govern initial selection. These times apply to this CPU and host load.

| Build | Cold import, s | Under 30 s |
|---|---:|---|
| base | 34.76 | no |
| exchange | 25.05 | yes |
| late-core | 21.38 | yes |
| late-moves | 18.56 | yes |
| moves | 25.73 | yes |
| rays | 25.74 | yes |

Every measured build passed the 50 MB package, 2 GB process, endgame probe, start and consecutive search checks. Refer to each cold record for the 78 runtime file digests and measured resource use. Empty-cache imports on the competition host may differ.

## Reproduction and limitations

Use the [harness correction](CORRECTION.md) with the original plan. After the first three comparisons, the supervisor was stopped for an operator pause. The last active comparison wrote a complete 328-row record. On resumption the script checked all three saved comparisons, created the two eligible combined builds and ran the remaining four comparisons. The verification pass reproduced the choice and checked all 328 rows for each comparison. No incomplete timing entered the results.

The full hybrid board with deferred updates and compiler options gave **24.32%** more paired throughput and **24.74%** more aggregate CPU throughput. Both components also improved in isolation. The observed combination is faster than a product of the individual estimates would suggest. Differences in generated code or the timing environment could contribute. Test the interaction on the actual new network next. The 34.76 s cold result for the incumbent is a risk under the final's 30 s limit. It has also imported successfully on this host in other measurements. This comparison cannot certify EPYC import time.

[Strategy review](REVIEW.md)

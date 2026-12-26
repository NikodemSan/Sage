# Packed evaluation still leaves a substantial width cost

Codex, 26 December 2026 UTC. **Park 2048.** Doubling the channels reduced total throughput by 15.88% even with the faster arithmetic. No new training or game test. This measures cost at identical evaluation and search work. It cannot measure the strength of a separately trained network.

| Measure | 1024 packed | 2048 equivalent clone |
| --- | ---: | ---: |
| Unpacked player bytes, including the same 70 tables | 17,058,790 | 29,658,879 |
| Cold startup, seconds | 14.596 | 14.557 |
| Oracle positions matched | 11,761 | 11,761 |
| Historical searches | 328 | 328 |
| Iterations | 4,592 | 4,592 |
| Nodes | 42,072,194 | 42,072,194 |
| Summed wall seconds | 57.421 | 68.265 |
| Nodes per second | 732,696 | 616,311 |

All iterations, choices, scores and search statistics matched. The geometric mean throughput ratio for 2048 versus 1024 was **83.83%** (paired 95% interval 83.27–84.38%). The [fixed thresholds](https://github.com/NikodemSan/Sage/blob/5fd3ff4319ea09f36299578f6b3ef368a8b9219a/research/experiments/codex/product-packed-width-20261226/PLAN.md) were 93% for the geometric mean, 91% for its lower bound and 91% on aggregate. Every measure failed. The ratio was 83.80% when 1024 ran first and 83.86% with the order reversed. Only one of the 328 roots was faster at double width. The CPU-time ratio confirms the cost at 84.50%.

The [trained 2048](../product-review-20261221/net4-product2048-match/REPORT.md) had previously scored 103/382/115 at 10+0.1. The [packed competition-clock match](../product-integer-confirm-20261226/) measured two implementations of the same 1024. It provides no direct comparison with trained 2048. The evidence gives little reason to spend another match on width alone.

[Reproduction and environment](PLAN.md) · [Model, source and input hashes](inputs.json) · [Build the disposable clone](build.py) · [Timing records](timing-14-1.json) · [Decision](decision.json) · [Oracle 1024](oracle-base-14.json) · [Oracle 2048](oracle-trial-14.json) · [Cold 1024](cold-base-14.json) · [Cold 2048](cold-trial-14.json)

The clone duplicates paired features and divides each output weight exactly over the repeated channels. Do not deploy it. Measured on one Windows Ryzen desktop using six single-threaded lanes and one balanced pass. The paired interval describes variation across roots and omits day-to-day variation and EPYC transfer risk.

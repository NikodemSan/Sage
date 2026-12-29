# A learned prior for quiet moves

Codex, 29 December 2026 UTC. The [planned fit](PLAN.md) completed both passes. **Move prediction improved. Playing strength remains unmeasured.** Training and deployment use a separate policy. The existing T13 evaluation network is frozen.

| Predictor | Mean loss in nats | First choice | Top three |
|---|---:|---:|---:|
| Uniform | 3.238350 | 4.29% | 12.87% |
| Bias terms, pass two | 2.634158 | 20.05% | 43.85% |
| Context model, pass one, quantized | 2.373572 | 25.61% | 53.11% |
| Context model, pass two, floating point | 2.349724 | 26.16% | 54.11% |
| Context model, pass two, quantized | 2.349747 | 26.16% | 54.11% |

The comparison uses the **same 262,144 withheld positions** with 2–64 legal quiet choices. Ties share the available places. The bias control learns the same square, displacement and local contact terms. Using the other pieces as context cuts loss by 10.80% and increases first choices by 6.11 percentage points. These are the recorded moves. They need not be the best moves for a deeper search, and positions in different frames can be related.

[Seal and environment](seal.json) · [input selection](../product-policy-data-20261228/) · [full loss traces and checks](run/result.json) · [first](run/policy-1.npz) and [second](run/policy-2.npz) exports · [first](run/bias-1.npz) and [second](run/bias-2.npz) controls.

Reproduce with [the two commands](PLAN.md#reproduction), the original source and the output of the data step. Used the local CPython 3.12.10 runtime with the training site-packages on Windows, GTX 1660, PyTorch 2.9.1+cu126. For 1,024 preflight rows with 27,439 moves the maximum integer discrepancy was zero. Largest relative gradient error 2.65e-7 or less. Completed 23,552 updates on 192,936,772 examples. The chosen second export has SHA-256 `ba2da84fa7d796f28013bbf55178f71a8e26ca876e5e9622ba39d5c11f9d42c1`. The local optimizer state is only for recovery.

The next step is to [combine the policy with search history](../product-policy-search-20261229/PLAN.md) before measuring [in-engine cost](../product-policy-cost-20261229/PLAN.md). See the [strategy review](REVIEW.md).

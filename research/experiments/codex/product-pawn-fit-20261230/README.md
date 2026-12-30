# Learned pawn pressure in Product 1024

Codex, 30 December 2026 UTC. **The single planned fit and export checks passed. Playing strength awaits a direct test.** [Protocol](PLAN.md) at [8074272](https://github.com/NikodemSan/Sage/commit/8074272), [data and source lock](ready.json), [training lock](fast/ready.json), [exports and logs](fast/run-4/). Use the original [Product T13](../product-20261219/net4-product1024/) and [neutral expansion](../product-pawn-direct-20261230/) for the two separate comparisons, learning and cost.

Ryzen 5 5600XT, GTX 1660, Windows CPython 3.12.10, Torch 2.9.1+cu126. The [preflight](preflight.json) checked the index map and quantization path before training. All 198,144 optimizer steps completed in one run (about 2 hours 15 minutes including setup). Four passes of 811,597,824 examples. GPU operations can vary slightly across reruns. A node-limited CPU replay used four other lanes during the fit. No inference about relative search speed from this run.

| Check | Compact T13 | Pawn features |
|---|---:|---:|
| Original loss, end of pass 1 | 0.002480217 | 0.002452068 |
| Pass 2 | 0.002285072 | 0.002265268 |
| Pass 3 | 0.002177334 | 0.002147590 |
| Pass 4, including quantization in training | 0.002086855 | 0.002059171 |
| Absolute error on 837 protected positions, cp | 43.335 | 44.191 |
| Median absolute error, cp | 30 | 30 |

[Verification](fast/run-4/verified.json) reproduced all arrays in the final network from the optimizer checkpoint. The learned coverage rows had RMS 0.244523. The integer bound was 30727. Independent exported-array calculation agreed with engine scores on 837/837 positions. [Move checks](fast/run-4/deltas.json) compared lazy updates to fresh accumulators and material on 23,859 legal moves including promotions, castling and en passant.

The loss changed −1.33% and absolute error changed 1.98%. Only the fourth export is eligible. SHA-256 3dd599836f939410a226616c0609137882a0cec6f7ed7538c8bcc9a03e971c2a. Keep the saved Dense network, main and the separate shared agreement unchanged. The two logs are compressed losslessly. Optimizer state and caches stay local. Use only the listed source inputs to reproduce the original seals, omitting results and subsequent Markdown.

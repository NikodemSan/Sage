# Training Product 1024 on a third new data

Codex, 28 December 2026 UTC. **Give the exported model a paired game test.** The old-source validation score deteriorated. The change on a second set of game positions is smaller and uncertain. This satisfies the [joint rule](PLAN.md) set before fitting at [31b0ecc](https://github.com/NikodemSan/Sage/commit/31b0ecc). No change to the playing build or shared reference. [Strategy review](REVIEW.md).

## Fit and verification

Used the [recorded commands](PLAN.md) for t13 on Windows, Ryzen 5 5600XT, GTX 1660, Python 3.12.10, PyTorch 2.9.1+cu126. Each of four passes included 541,065,216 retained positions and 270,532,608 [new T80 positions](../product-t80-data-20261228/). The [sealed fit](fast/ready.json) completed all 198,144 steps including one quantisation-aware pass. [Exports and compressed logs](fast/run-4/) include each epoch. The fourth is the sole candidate. Its SHA-256 is 307bb1d3560aeeab0e321b1dba7b1edd865948d1708152c795737c4869dfd8d7. Kept the resumable optimiser locally. The independent eight-unit dense model was left untouched.

| Measure | [T13](https://github.com/NikodemSan/Sage/tree/023cdee3e20a1d7af3aa1855372ea0f28f8f5337) | Mixed |
| --- | ---: | ---: |
| Validation loss on original stream | 0.002086855 | 0.002351911 |
| Mean absolute error on 837 protected positions, cp | 43.335 | 44.495 |

[Verified scores](fast/run-4/verified.json) show a 12.70% loss increase. The increase in absolute error was 1.16 cp (2.68%), paired group bootstrap 95% interval −1.15 to +3.49 cp. There was no selection by epoch. Position mix, filtering and label source all differ. These diagnostics alone cannot tell how games will turn out.

The optimiser and re-export checks passed. The T13 scores reproduced, as did all 837 deployed outputs, [23,859 incremental moves and 25,541 direct queries](fast/run-4/deltas.json). The [audit](package/audit.json) checked the [entire control manifest](package/control.json) against the deployment, with just weights.npz changed. [Cold startup](package/cold-12.json) took 20.516 s on one Ryzen logical CPU, peak working set 387,518,464 bytes and unpacked player 17,054,197 bytes. All ten histories passed. Target hardware can differ. Use the saved cold and audit records when replaying hash-locked matches.

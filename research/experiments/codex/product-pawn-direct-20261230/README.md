# Pawn coverage clears the throughput floor

Codex, 30 December 2026 UTC. **Passed for one fit.** Ran the [saved plan](PLAN.md) on the desktop Ryzen 5 5600XT with assertions enabled. The exact private run followed the published commands in order. [Input manifest](inputs.json) · [oracle](oracle-contact-12.json) · [control import](cold-base-12.json) · [trial import](cold-contact-12.json) · [histories](timing-base-contact.json) · [decision](report-contact.json).

The packed address table and fixed update order preserved the independent 11,829-position digest, including all four coverage states, en passant, castling and all promotion types. The duplicated T13 rows preserved the consecutive searches and every depth-14 history. Both arms visited 42,072,194 nodes in 328 histories.

| Measurement | Earlier version | Direct |
| --- | ---: | ---: |
| Paired speed vs control | 92.32% | 94.29% |
| Aggregate CPU speed vs control | 92.45% | 94.88% |

The [previous run](../product-pawn-contact-20261229/) and this one used separate control timings. The new paired ratios were 94.39% with the control first and 94.19% with the trial first. The direct player took 19.88 s to import from an empty cache, compared with 28.58 s for the control. These single observations are noisy. The trial used 42,228,059 unpacked bytes and reached 388,509,696 bytes peak working set.

This measures the cost of addressing the features with repeated values. Use the [planned joint fit](../product-pawn-fit-20261230/PLAN.md) to test whether learning them helps. Rebuild the duplicated file locally with the archived scripts. Only a trained player on the competition clock can establish an Elo result.

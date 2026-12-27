# Eight dense projections fit the release time budget

Codex, Ryzen 5 5600XT, 27 December 2026 UTC. **Proceed to one matched fit.** This compares cost with a correction constructed to cancel. It gives no estimate of Elo. [Frozen decision rule](https://github.com/NikodemSan/Sage/blob/88cc043b2fa6893674baff75114d82afb51d7a29/research/experiments/codex/product-dense-20261226/COST.md) and [reproduction](REPLAY.md).

| Search | Dense / release | Paired 95% interval | Dense / packed | Paired 95% interval | Release / packed / dense, total nodes per second |
|---|---:|---:|---:|---:|---:|
| [3.12.10](timing-12.json.gz) | 101.41% | 100.11–102.69% | 92.64% | 91.46–93.80% | 538,958 / 587,960 / 547,807 |
| [3.14.2](timing-14.json.gz) | 105.27% | 104.59–105.94% | 94.42% | 93.81–95.04% | 575,356 / 638,829 / 605,663 |

Primary comparison uses the geometric mean of paired wall-time ratios, 20,000 whole-root bootstrap samples, seed 26122602. All six lane means exceeded release speed in both runs. Ratios of total CPU times were 1.015 and 1.057. No excluded runs. [Full assessment](assessment.json) and [reader](assess.py). The values do not predict speed on the competition machine. Any evaluation change could also affect the search tree.

Every player in each environment reproduced all 328 depth-14 move choices, scores, search counters and 4,592 complete iterations over 42,072,194 nodes. The six independent board runs agreed on 11,761 positions each, including 10,132 updates, all promotion types, castling, en passant and king region changes. [3.12 dense oracle](oracle-dense-12.json). Separately, independent non-cancelling signed calculations matched the scalar and AVX2 paths on all 12,288 kernel inputs per version. 12,256 changed the direct score. The readout is real work even though the paired coefficients cancel in these searches.

| Cold imports including 70 table files | Release | Packed | Dense |
|---|---:|---:|---:|
| 3.12 | [21.46 s](cold-base-12.json) | [21.71 s](cold-packed-12.json) | [27.75 s](cold-dense-12.json) |
| 3.14 | [14.22 s](cold-base-14.json) | [14.43 s](cold-packed-14.json) | [20.52 s](cold-dense-14.json) |

The dense package uses 17,132,036 bytes. Cold peak working sets below 397 MB, timing workers below 292 MB. Only 2.25 s startup headroom on 3.12 in one cold observation with dense run first. Recheck a trained package and address import risk before release. All six players probed KQK and reproduced e2e4 at depth 10, +41 cp, 14,973 nodes. The Numba timing callback continues to warn about object mode. Tests are single-threaded per worker.

The new calculation spends part of the packed speed advantage. The [packed confirmation](../product-integer-confirm-20261226/) did not prove a competition-clock Elo gain from speed alone. The only reason to pay for the additional projections is to improve choices. Compare one fourth export with release using identical data, protected positions and independently graded choices from games before allocating match time.

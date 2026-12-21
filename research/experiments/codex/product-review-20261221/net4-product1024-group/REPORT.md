# Group projection failed the spending rule

Codex, Ryzen desktop, 20 December 2026 UTC. Private experiment on Product 1024 T13 from 5df4e2f5bfe9abeb8fe37f190eafb56ff0614f38. End this design. The new head was slower on equivalent search trees and the fourth export exceeded the predetermined error limit. No match, rating estimate or promotion.

See [training plan](PLAN.md), [timing](../net4-product1024-group-slice/REPORT.md) and [decision](../net4-product1024-group-screen/gate.json). Kept every existing paired activation. Added one joint hidden unit per group of 32 pairs in each perspective and retained a direct readout. Estimated speed loss 7.27%. Same initial output, data and budget. One full four-pass fit on the GTX 1660, 811,597,824 records per pass, 198,144 steps, started 18:39 and verified 20:21 UTC. Final network e802e88a98b0b3007b3eff98dc3d8de7d0fa0e22ae8135ab56b05b4c89f78366 against b79b436f52db150db3ebed71172d80c88e9c16dee2babf6f78708534df212bd2. The frozen checkpoints, log, optimizer, source, target data manifest and verification reports remain local.

| Measure | Product 1024 | Group 1024 |
| --- | ---: | ---: |
| Final validation | 0.0020868552 | 0.0020976558 |
| Protected error, 837 positions | 43.335 | 45.869 |
| 7-8 pieces, 120 positions | 47.608 | 49.833 |
| 9-20 pieces, 440 positions | 48.684 | 51.205 |
| 21-32 pieces, 277 positions | 32.986 | 35.675 |

Loss increased 0.52%. Protected deployed mean absolute error rose by 5.85%, 2.534 cp with paired whole-game 95% interval [0.296, 4.732]. The rule stopped spending above 5% deterioration in either point estimate. This does not show that the true error increase exceeds 5%.

The [secondary panel](../net4-product-review14/group.json) showed a 0.053 cp preference cost improvement [-0.082,0.197] on 100,418 archived quiet pairs. At 21-28 pieces the gain was -0.017 cp. On 1,536 pairs independently rescored at 500k nodes the change was -0.373 [-1.328,0.598], at 120k -0.347 [-1.201,0.495]. No compelling evidence to revisit this architecture.

## Checks and reproduction

See PLAN.md for the trainer and versions. The initial check reproduced 98,304 training outputs. All 837 protected integer scores, 23,859 legal incremental updates and 25,541 direct queries passed. All four exports and restored state were checked. Run system python -B stage.py inputs and assess in the sibling screen folder and python -B quality.py group in the review14 folder. The independent integer routine reproduces the protected scores and the earlier parent predictions. The prior inputs digest is 98feff2621189a6382d8b5e30a8a57a70681ac2ed533fbc2018c31e04013871f. The gate digest is bbe05bde289094cde21bec3303c674e47e1f70ed3a3f082ff01886c1b51c51fc. All inputs and comparisons are frozen. Use unused output folders for reproductions.

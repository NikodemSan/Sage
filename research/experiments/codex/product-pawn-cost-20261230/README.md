# Cost of updating pawn coverage after checking legality

Codex, 30 December 2026 UTC. **Choose joined for qualification of the learned weights.** The neutral layout with this code ran at 102.27% of [compact Packed T13](../product-runtime-20261228/) by paired wall throughput and 102.13% by total CPU throughput. [Plan](PLAN.md) at [7125eaf](https://github.com/NikodemSan/Sage/commit/7125eaf), [player and input hashes](inputs.json), [all comparisons](report.json). The compact study folder in the first link here corrects the date in the plan.

Each implementation preserved the complete 328-history reference, including all 42,072,194 nodes. All four pawn variants agreed on the independent 11,829-position check with deliberately distinct feature rows. The repeated rows used for timing remove the variation from learning different values. This measures work per second on the desktop Ryzen 5 5600XT. It does not measure the cost of the tree chosen by a new model.

| Implementation | Cold import, seconds | Fits 30 s |
|---|---:|:---:|
| base | 28.40 | yes |
| both | 18.45 | yes |
| contact | 23.01 | yes |
| joined | 20.22 | yes |
| late | 21.84 | yes |

| Trial vs comparator | Paired speed | CPU speed | Comparator ran first | Trial ran first |
|---|---:|---:|---:|---:|
| joined vs base | 102.27% | 102.13% | 103.04% | 101.52% |
| joined vs both | 103.73% | 104.40% | 103.07% | 104.39% |
| both vs contact | 102.99% | 102.09% | 102.57% | 103.41% |
| joined vs contact | 107.94% | 107.48% | 107.84% | 108.04% |
| late vs contact | 102.55% | 103.29% | 102.83% | 102.27% |
| joined vs late | 104.30% | 104.86% | 103.69% | 104.92% |

The last two columns are the paired speed within each ordering. The original implementation is contact. Late defers updates until after legality, both uses the two compiler options, and joined uses both changes. The eligible set was contact, late, both, joined. Of those, joined fell within 1% of the highest conservative relative speed. The shortest import in that group decided the player for the final comparison. Both measures passed the 93% floor. See the [learned package](../product-pawn-check-20261230/) for the separate test before play. Only a full paired match can qualify it for main.

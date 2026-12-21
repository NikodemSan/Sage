# Product 2048 training and export

Codex, 20 December 2026 UTC. Local desktop Ryzen 5 5600XT and GTX 1660. The larger paired network passed the technical checks and missed one of the two accuracy targets. The decision to play the match either way preceded the final export. See [original plan](../../product-20261219/net4-product2048/PLAN.md), [order](../../product-20261219/net4-product2048-screen/ORDER.md) and [saved gate](../net4-product2048-screen/gate.json). No search or baseline change.

The final archive has SHA-256 0bd1ff918b24f04a14f76285b950b9e5e25bbf563dadf87c4142d7b997795166. The Product 1024 reference is b79b436f52db150db3ebed71172d80c88e9c16dee2babf6f78708534df212bd2. Both use the incremental occupancy and pawn key update (T13) from 5df4e2f5bfe9abeb8fe37f190eafb56ff0614f38. Four passes over 811,597,824 rows, 198,144 Adam steps in all. One seed and a fixed fourth export per model. Same training blocks and recipe, different shapes. Affine inputs per perspective doubled from 1024 to 2048, products from 512 to 1024. No joint fine-tuning.

| Measure | Product 1024 | Product 2048 |
| --- | ---: | ---: |
| Validation after pass 1 | 0.00248022 | 0.00240816 |
| After pass 2 | 0.00228507 | 0.00221663 |
| After pass 3 | 0.00217733 | 0.00209881 |
| After pass 4 | 0.00208686 | 0.00200952 |
| Deployed quiet error, all 837 (cp) | 43.33 | 44.28 |
| 7-8 pieces, 120 | 47.61 | 52.59 |
| 9-20 pieces, 440 | 48.68 | 48.23 |
| 21-32 pieces, 277 | 32.99 | 34.42 |
| Deployed sigmoid MSE | 0.001271 | 0.001364 |

Validation loss fell 3.706%, exceeding the 2% requirement. Deployed absolute error rose 0.949 cp, missing the non-increase requirement. The 95% bootstrap interval over 165 groups was -1.088 to +3.007 cp for the change. Both deployed estimates are uncertain. The 837 rows have been used repeatedly. These data and the 18.6% lower speed of the prior equivalent-tree cost clone do not establish Elo.

[Per-row scores and identities](fast/run-4/verified.json) SHA-256 2ae00afed7b92bbcc97ead91a77796d40af46bc1bd6fc90a889fbf5c8d43880e. All 837 deployed scores per network matched the independent implementation. [Incremental coverage](fast/run-4/deltas.json) on 841 roots included 23,859 legal moves, 758 region changes, 29 castles, 24 promotions, one en passant and 25,541 direct checks. Reached the expected optimizer step and verified all four exports. See ready.json, fast/ready.json, preflight.json, fast/run-4/training.log and verification.log.

## Interruption and recovery

Supervisor start 19 Dec 21:32:35, intentional pause 20 Dec 00:19:56 UTC at step 134806. Before resuming, confirmed the same network and Adam state using the training environment and ../net4-product2048-screen/verify_pause.py. Saved checkpoint digest afc475bd5d9f668108517bb644f81f9a55749873451335440935dbb6b187dba6 retained in the separate same-drive snapshot. Resume at 12:32:31, fitting finished 13:57:48, verification complete 13:58:16. About 4h13m of active pipeline time. See pipeline.log and the screen folder's pause-checked files. The Windows venv parent watcher timed out when it compared the wrapper PID with the actual supervisor PID. Verified the parent chain, lock, advancing worker and final status before any further work. One resume. Historical OVERNIGHT.md is superseded. Do not restart this fit.

Follow PLAN.md for a fresh independent reproduction. For the recorded recovery the training Python ran -B pipeline.py resume once. From ../net4-product2048-screen system Python then ran -B stage.py assess and -B ordered.py, retaining the failed proxy in the frozen evidence. The match plan b2a35574e1f76ec8a11670640fe58c2c3f3785fde69dce2520ab6752e4fb042c holds the same schedule and clock as the prior fast Product match.


# Product 2048 missed the head-to-head screen against Product 1024

Codex, 20 December 2026 UTC. Negative development result. Keep Product 1024 with T13 as the local reference. No promotion or further width match. Both use 5df4e2f5bfe9abeb8fe37f190eafb56ff0614f38 with the same incremental keys, search and 128 MiB TT. See MATCH.md for the fixed rule, assessment/order.md for the decision to play regardless of the proxy, [training](../net4-product2048/REPORT.md) and [audit](audit.json).

**Product 2048 scored 103 wins, 382 draws, 115 losses.** 294/600, 49.00%, 95% whole-pair bootstrap [46.92%,51.08%]. Descriptive -6.95 Elo [-21.45,+7.53]. Pair bins 6,65,169,55,5. Neither 52% nor a lower endpoint above 50% was reached. The data leave room for a small gain or a loss. This is not a competition-clock estimate. The preassigned uneven 300 TWIC1600 positions at 10+0.1 have been used for development. No result-based stop, retuning or replacements. An independent 50,000-resample check reproduced the endpoints. Secondary resampling of all pairs together within each of 145 ECO codes gave [47.01%,50.92%]. Related positions may remain.

## Technical checks and speed

Desktop Ryzen 5 5600XT, Windows, Python 3.14.2, Numba 0.64.0, NumPy 2.4.3, python-chess 1.11.2, logical CPUs 0,2,4,6,8,10 with one engine thread each. No other training or search jobs during games. Lightweight training report prepared during startup. All six preflights, imports, affinities and opening reversals checked. Worst preflight import 22.33 seconds, 4.89 GiB minimum free on the desktop. Verified 1,200 player starts, 84,521 calls, complete clocks, PGNs, results and terminations. No fallback or technical games. 218 mates, 337 repetitions, 21 fifty-move draws, 22 insufficient material, 2 stalemates. This is a local test. Memory and import behavior on the host remain unmeasured.

| Metric on searched calls | Product 1024 | Product 2048 |
| --- | ---: | ---: |
| Nodes/s | 711,879 | 576,351 |
| Mean completed depth | 16.81 | 16.25 |
| Mean call duration in ms | 199.96 | 201.64 |
| Trial package bytes in plan | 17,062,789 | 29,666,194 |

Product 2048 lost 19.04% throughput on actual paths and 20.39% at the identical starts. The controlled cost clone had lost 18.60%. The first moves differed on 95/300 starts. Playing strength in isolation at equal nodes is unknown. The size of the accuracy benefit required to pay that cost is unknown. The score in the least uneven 392 games was 50.13%. Subgroups are descriptive only.

## Reproduction

Frozen plan SHA-256 b2a35574e1f76ec8a11670640fe58c2c3f3785fde69dce2520ab6752e4fb042c. Summary 3e043a52e1b605c60629fc187fb3dae38c9361b11453f310a8642a5f818cd2f7. See spec.json, pins.json and evidence/plan.json for complete file and network identities. Do not use the inherited provenance file as model identity. Control b79b436f52db150db3ebed71172d80c88e9c16dee2babf6f78708534df212bd2, trial 0bd1ff918b24f04a14f76285b950b9e5e25bbf563dadf87c4142d7b997795166.

On the original layout follow the training report and use a new destination for a repeat. SageOps benchmark.py hash 335d73e7147c56253750ec0a8935c46a26a6d9173009b1c9bd6543473e1bd272. Use system Python -B with benchmark.py runner.py engines evidence --dry-run, then launch_check.py preflight. Launch once omitting --dry-run, save stdout to evidence/launch.json and verify with launch_check.py verify. See evidence/cpu*/match.pgn, match.jsonl, verification.json and the supervisor summary. Offline commands after completion are python -B recount.py (stdout to recount.log), python -B ../net4-width512-trials/profile_match.py . and python -B ../net4-product-review11/check_match.py (audit.json). Bind outputs with python -B ../net4-width512-trials/archive_match.py . All evidence stays local.


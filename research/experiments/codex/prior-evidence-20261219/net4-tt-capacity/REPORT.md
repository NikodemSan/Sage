# Net 4 transposition table capacity

Codex, 14 December 2026 UTC. Local verification on Ryzen 5 5600XT. No promotion or new games. This screen estimates work and move quality on retained histories. It cannot measure Elo.

## Fixed-depth mechanism

[Plan](PLAN.md), [source hashes and archived lines](plan.json), [counts](summary.json), [forced-move grades](quality.json), [selected deeper probes](deep-plan.json).

**Source correction.** The D18 pilot used the reference named pin in the earlier move-generation experiment. Its board and search source hashes identify the *incremental pawn-key* variant of 5df4e2f. This was identified when cross-checking sources before the equal-time run. The pilot plan's original description and all measurements remain intact. The equal-time run used the actual Git blobs at 5df4e2f5bfe9abeb8fe37f190eafb56ff0614f38 and changed only TT_BITS. All 192 fixed-depth results were checked against the clean builds, including each iteration's move, score, depth and node count. The control here checks the combined effect of changing the source and removing the instrumentation on this sample. It does not imply universal parity.

Six games, first eight own turns each from the earlier combined-speed-build comparison's control arm. At each size a fresh engine followed each recorded line, including earlier decisions where it preferred another move. The TT and histories persisted until the next game. The throttled worker passed the D16 fixture. Ratios below use actual stores, including updates, and actual main and quiescence probes. An eviction counts a different key replacing an occupied slot with stored depth of at least eight. This does not show whether that entry would have been useful.

| MiB | Deep evictions per million stores | Main direct returns | Quiescence direct returns | Total D18 nodes | Moves changed vs 128 | D24 mean change, pp |
|---:|---:|---:|---:|---:|---:|---:|
| 64 | 997 | 9.500% | 9.058% | 20,897,261 | 12 | -0.019 |
| 128 | 525 | 9.676% | 9.216% | 21,196,212 | 0 | 0 |
| 256 | 276 | 9.757% | 9.118% | 21,695,477 | 11 | -0.363 |
| 512 | 141 | 9.882% | 9.095% | 21,237,523 | 14 | -0.313 |

Moving from 128 to 512 MiB reduced deep evictions per million stores by 73%. It increased direct main returns by 0.207 percentage points. Nodes rose 0.19% overall despite falling in four of six games. Neither larger size met the work or quality gate. No TT replacement policy change was tested.

Stockfish 18 graded 42 distinct choices across 19 positions. Both larger sizes appeared positive at D20 and D22. In case 29 both switched from a7a6 to c7c3. The latter changed from -34 cp at D22 to -231 at D24 and -334 at D28, compared with -84 for a7a6 at D28. This case accounts for the sign reversal. Other sizes also had real recoveries. In case 42 b5b4 evaluated at -14 versus -67 for castling at D28. All 11 selected choices at five positions reproduced their earlier grades on deeper recheck. This shows how unstable small-sample rankings can be.

## Equal-time decision test

[Protocol](EQUAL.md), [frozen builds and histories](equal/plan.json), [results](equal/summary.json). A separate all-size comparison was warranted because the pilot averaged only 442k nodes per decision. In the earlier [opponent comparison](https://github.com/NikodemSan/Sage/blob/91fd2620f870994cfa543e244f9743b67f9501a7/research/experiments/codex/ryzen/net4-occupancy-v9-120p05/evidence/REPORT.md) Sage searched a median 36.8M nodes through its first 20 decisions.

Ten own turns each from six different archived starts, two passes in reverse order, all four sizes, 480 searches. The positions were fresh relative to the pilot but already present in earlier research. Concurrent starts used logical CPUs 0/2/4/6/8/10, one worker per physical core. Each run had one thread, the Net 4 weights e828d392dd77208ca1d5da81e8dfead9183acd71e94d1537035eb12f53f865e6 and default parameters. Each turn had a 2000 ms hard stop with the soft limit effectively disabled. No rescue. This is an internal API test under a fixed budget. It does not test normal time management. The main comparison uses all selected moves, including partial iterations. Import time is one observation with an empty Numba cache per size, four simultaneous imports. Peak process working set is the maximum across cold and timed runs, including the parity check. Competition hardware and Python differ.

| TT MiB | Cold seconds | Peak working set MiB | Nodes/s | Mean depth | Repeat changes / 60 | D24 pass 1, pp | D24 pass 2, pp |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 64 | 16.59 | 312 | 728,527 | 22.17 | 11 | +0.489 | +0.169 |
| 128 | 17.81 | 378 | 721,595 | 22.22 | 10 | reference | reference |
| 256 | 16.85 | 505 | 717,234 | 22.13 | 8 | +0.165 | -0.082 |
| 512 | 17.98 | 760 | 707,923 | 22.20 | 8 | -0.251 | +0.095 |

The 128 MiB reference searched 1.44M nodes per decision on average. Every search stopped on the hard budget. Observed mean times for the four builds were between 2000.22 and 2000.26 ms. A bigger TT costs additional RAM and reduced aggregate throughput by 0.60% at 256 MiB and 1.89% at 512 MiB. No credible advantage in completed depth appeared here.

All 56 moves in the 24 positions with disagreement, including repeat-only disagreements, received independent forced-root evaluations. One Stockfish thread, 64 MiB hash, clear before each choice, history from the archived start. Points are the mover's win probability plus half the draw probability expressed as a percentage. Differences include agreements as zeros. D20, D22 and D24 share one search. Deeper sensitivity selectively substitutes D28 for all moves in positions where maximum spread reached five percentage points at any recorded depth. These grades estimate relative choice quality. Nearby positions are correlated. The sample has only six games and three non-reference sizes.

64 MiB was 0.96% faster and the only arm passing the exploratory screen. It averaged +0.329 points at D24, with a leave-one-game-out range of +0.192 to +0.431. Both passes were also positive at D22. Only two positions (indices 0 and 30) had the same disagreement between 64 and 128 in both passes. They contributed -0.20 and +1.55 points respectively before averaging over 60 positions. Almost all of the observed difference comes from decisions that varied on repeat. At D24 six stable disagreements for 256 included a 7.9 point loss and a 3.25 point gain. Both stable disagreements for 512 were small losses.

The D28 sensitivity analysis included 27 moves across 11 positions. All earlier-depth grades matched on replay and the verifier checked 303 PV records. Sensitivity means were +0.404, +0.165 and -0.285 percentage points for 64, 256 and 512 respectively. At position 38 the D24 loss for 256 reversed at D28. The largest D24 loss for 512 occurred at position 17 and grew on deeper inspection. See the per-pass deltas in equal/summary.json and the moves in equal/grades.json.

**Decision.** Retain the 128 MiB comparison pin. Park 256 and 512. Keep 64 as a low-cost candidate for independent replication on unseen games. Its small throughput benefit and positive decision screen do not justify a promotion. The duration and game selection here do not resolve whether smaller tables would lose useful deep entries later in full games. Give the planned clock redistribution experiment higher priority than a large TT-only match.

## Reproduction

Python 3.14.2, NumPy 2.4.3, Numba 0.64.0, python-chess 1.11.2 on Windows. The root of this experiment sits beside net4-movegen-occupancy, net4-occupancy-v9-120p05, net4-pawn-key-v9-120p05 and net4-search-scaling-inputs. A Sage Git checkout is one level above their parent. The [archive](https://github.com/NikodemSan/Sage/tree/91fd2620f870994cfa543e244f9743b67f9501a7/research/experiments/codex/ryzen) supplies the match logs and plans. The ingredient hashes are checked by the scripts. Preserve file line endings for provenance. Stockfish 18 AVX2 is external, SHA-256 c86215fa1977d53b82ed854540a4c7b025be4cd042276c85ba3de53fb9118911.

In a fresh output directory with the same scripts and plans written in Markdown, run python -B prepare.py, python -B guard.py, then python -B grade.py. The deeper D18 follow-up uses the saved deep-plan.json, an empty deep directory and python -B deep.py. Its cases are all positions where any tested size differed from the reference by at least five expected-score points at D20, D22 or D24. Run python -B equal.py then python -B score.py. No engine search is needed to verify existing data with python -B verify.py. The verifier requires the adjacent source archives and the restored, hashed build files. Files under preflight-source belong to an aborted preparation attempt. Compiled caches, duplicate assets and this directory are excluded from the inventory. No private paths or third-party engine executables are needed in the report.


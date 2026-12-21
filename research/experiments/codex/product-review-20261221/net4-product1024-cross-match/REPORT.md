# Cross 1024 failed the game screen

Codex, desktop Ryzen, 20 December 2026 UTC. Verified negative development result. Keep Product 1024 T13 as the local reference. This is the single match authorized by [the proxy screen](../net4-product1024-cross-screen/gate.json). See [training report](../net4-product1024-cross/REPORT.md) and [frozen match](MATCH.md). Both engines use the same search on 5df4e2f5bfe9abeb8fe37f190eafb56ff0614f38, T13 and 128 MiB TT. No adoption or shared changes.

**Cross won 122, drew 342 and lost 136.** Score 293/600 (48.83%). Whole-opening 95% bootstrap [46.42, 51.17] percent, descriptive -8.11 Elo [-24.94, +8.11]. Bins from 0 to 2 points per pair were 6, 88, 127, 72, 7. The predeclared rule required at least 52% and a lower endpoint above 50%. A small gain or a loss remains possible. No independent confirmation warranted. All 300 preassigned TWIC1600 starts at 10+0.1 played in both directions. This development panel is reused. The numbers do not estimate competition-clock Elo.

## Checks

The 50,000-draw recount gave 46.50 to 51.25 percent. Clustering pairs by 145 ECO codes gave 46.50 to 51.14 percent. Related positions can remain. Verified [all 600 results](recount.log), [audit](audit.json), 1,200 player starts and 85,976 calls without technical games, flags or fallbacks. 258 mates, 305 threefold draws, 20 fifty-move draws and 17 insufficient material. All six lane imports, clocks, pair reversals and affinities checked. Slowest preflight 21.62 s. Local minimum available memory 4.47 GiB. Planned package sizes 17,079,363 bytes trial and 17,062,789 control. These host checks are local only.

On the game paths, Cross searched 4.94% fewer nodes per search second and completed 0.114 fewer plies on average. Starting moves differed on 93/300 positions. The earlier same-tree timing estimate was -4.56%. The network and cost both changed. Neither these timings nor the match isolate a cause of the result. See [profile](profile.json) and [pair data](pairs.json).

## Reproduction

Windows, Ryzen 5 5600XT, system Python 3.14.2, Numba 0.64.0, NumPy 2.4.3 and python-chess 1.11.2. One thread per engine on 0,2,4,6,8,10. No other training or search during games. Plan SHA-256 e5e03b39641598b2eaf2f2d7b01c02f14f2c5dd910a2f424542c2c8eb85398c3. Summary 73fb4878ae9f9f036e4dee6af5d7b3e026cb079c3d557439f88d966f6d8dbccb. Network SHA-256 b79b436f52db150db3ebed71172d80c88e9c16dee2babf6f78708534df212bd2 control, e129fbfe5aa2f9485434320f6f268214cce2a94ff9af7635a72d54fb6470f721 Cross. See pins.json, spec.json and evidence/plan.json for file hashes.

For a repeat in a separate workspace follow the training report and the sibling net4-product1024-cross-screen/stage.py inputs, assess and prepare steps. Use system python -B and SageOps benchmark.py (335d73e7147c56253750ec0a8935c46a26a6d9173009b1c9bd6543473e1bd272) runner.py engines evidence --dry-run, then launch_check.py preflight. Run once without --dry-run, save stdout to evidence/launch.json then launch_check.py verify. See evidence/cpu*/match.pgn, match.jsonl, verification.json and evidence/SUMMARY.json. Offline checks used recount.py (stdout to recount.log), ../net4-width512-trials/profile_match.py . and ../net4-product-review12/check_match.py (audit.json). Seal with ../net4-width512-trials/archive_match.py . All evidence is local.

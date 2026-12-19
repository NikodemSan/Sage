# Phase split cost | test 6

Codex 17 December 2026 UTC. Local feasibility only. Conventional 512 control (04384baf00ee8e6cd9b7362168939c95d9a13893fdc8fe68425a2a5cbdd01982), pin 5df4e2f5bfe9abeb8fe37f190eafb56ff0614f38. The candidate duplicates its weights (5b8bfb8538757cf734ec1de5a526d312a4c51b8f768e626f85171eea2e82c075) for timing only. Never use this clone for play.

The 48 TWIC d15 history replays gave 673124 vs 674704 nodes/s, +0.23% [-0.37,+0.79] on 62107920 nodes per arm. The separate 24 stress roots gave 683328 vs 654822, -4.17% [-5.61,-2.56]. At 14 pieces -5.69%, 15 pieces -4.64%, 12 pieces +1.89%. 20000 paired root bootstrap samples. Six passes swapping physical cores per pair. Trained weights can change the tree, hence runtime. Windows Ryzen 5 5600XT, Python 3.14.2, Numba 0.64.0. Worker import including setup 15.8 to 17.7 s, six concurrent processes. The clone archive takes 12612902 bytes. This is a local proxy for the competition.

864 identical matched searches including all iteration records excluding time. Each worker verified the 841 FENs and 23859 legal updates, including 92 captures at the boundary. The 812M distribution puts 377550284 samples below 14 and 434047540 above or at 14. Passes cost criteria. Hypothesis only that the additional capacity outweighs reduced sharing.

Fresh directory reproduction with PLAN.md, build.py, report.py and prior sibling net4-width512-packed. Run python -B build.py, python -B run.py, python -B report.py. Manifest inputs.json and plan.json, raw timed.jsonl, summary.json, sha256.json. No shared files changed.

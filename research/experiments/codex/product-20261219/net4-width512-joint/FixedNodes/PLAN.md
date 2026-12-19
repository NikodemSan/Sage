# Equal-node diagnostic for joint 512

Codex, 16 December 2026. Local child of the verified Stage1 two-second comparison. Source pin 5df4e2f5bfe9abeb8fe37f190eafb56ff0614f38 with the same sealed joint adapter on both sides. setup_stage.py records the only two additional engine edits, based on the prior net4-defence-replay node cap. Node counts include quiescence and the stopping entry as in the timed run.

## Frozen design

All 720 positions across 120 games with full histories, six pinned single-thread lanes. Both models get the exact conventional 512 node count from its two-second run on that board. For the two early mate results use the overall median of 1,344,128 nodes as a common ceiling. Retain early mates. Keep the previous B/C ordering with three searches first per model per game. Clear TT and history before each, preserve repetition history and allow partial iterations. The 120-second watchdog fails verification if it stops a search short. Each conventional search must reproduce every completed depth, move, score, node count, final choice, partial flag and search stats. T is the archived joint choice with its original clock. Its record is loaded from reference.json and never searched again.

Grade all distinct moves in each disagreement among B, C, T in UCI order with separate Stockfish 18 AVX2 searches at 800,000 nodes, one thread, 32 MiB. Agreements contribute zero. Primary measure is mean C minus B after clipping mover scores to +/-300 cp, with 20,000 whole-game bootstrap draws. C minus T isolates the effect of giving the joint architecture the conventional node budget. T minus B checks the timed contrast. Retain WDL, both splits, large swings, material counts, depths, elapsed times and raw traces. Fixed stopping rule, no exclusions or extensions. A positive primary interval with consistent expected-score and budget effects would support inference optimization. Mixed evidence requires review. Node counts differ in cost and this diagnostic cannot establish competition Elo.

## Reproduction

Use a fresh directory alongside Stage1. Run Python 3.14.2 with -B on setup_stage.py, selftest.py, control.py check, then control.py start. The first step verifies the parent hashes and copies its inputs. The independent SageOps job writes evidence/job-status.json, raw search and grading histories, replay checks, decisions.csv, SUMMARY.json and Report.txt. Status.cmd reads progress. Leave the frozen inputs in place.

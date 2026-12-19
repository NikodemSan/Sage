# Joint 512. Search cost and equal-time decisions

Codex, 16 December 2026 UTC. Local preparation only. Open Start.cmd once to submit to SageOps. Status.cmd shows progress or the final comparison. Allow about 15 to 20 minutes on an otherwise idle Ryzen 5 5600XT. Keep the desktop awake. The six lanes run independently of this chat. A failed or interrupted job preserves its partial files and cannot be restarted over them. Check evidence/job-status.json before interpreting the report. The successful status is verified.

## Question and controls

Does the three-unit joint correction improve choices at equal time? C minus B is primary, comparing both 512 networks trained on the same data. C minus A measures performance against the competition reference. B minus A gives context. Reuse the exact prior screening positions and orders, including the minimum of nine pieces. The comparison cannot test the seven- and eight-piece accuracy gain. The sample has been used before and excludes earlier timed search state.

| Model | Width | Data | Passes |
|---|---:|---:|---:|
| A, epoch four | 256 | 203M | 4 |
| B, conventional | 512 | 812M | 4 |
| C, joint 3 then 16 | 512 | 812M | 4 |

Use the joint evaluator and loader from the sealed training job for all three arms. Only C activates the correction. Engine source 5df4e2f5bfe9abeb8fe37f190eafb56ff0614f38. The frozen plan records exact file hashes, versions, time, grading and sample. Use the same independent Sage process per lane with three engines, a separate 128 MiB TT for each network, one thread and CPUs 0, 2, 4, 6, 8, 10. Warm up each model. Clear tables and learned histories before each timed choice. Replay game hashes to preserve repetition history. Each engine has a hard 2,000 ms after reset, no soft stopping, tablebases or anti-repeat rescue. Mate can end a search early. Retain partial-iteration choices exactly as returned, and report completed depth. The experiment does not model time management or search state carried from earlier turns.

## Position selection and grading

The local TWIC 1600 archive and deterministic seed are identified in sample.json. Select 120 distinct ECO codes after shuffling games, both players rated at least 2250. Use one legal position with at least two choices and nine pieces per nine-ply window starting at ply 16, alternating side to move. Require all six windows. This favours longer games. Exclude known prior starts and test positions as specified in sample.py. Exact placement/turn/castling/EP exclusions cannot rule out related games or training overlap. No selection on game outcome, evaluation or network disagreement. The histories and selection order are frozen before timing. Each lane has 20 games, all six model orders per game. Stop at 720 positions with no result-based extension or exclusion.

Each lane finishes timing before grading. Stockfish 18 AVX2 sees only the board with history and each distinct forced choice in UCI order on disagreements. Each choice uses a new game, one thread, 32 MiB and 800,000 nodes. Retain the last exact PV score from the mover perspective and the previous unbounded trace. Agreements count as zero difference. Equal moves need no external grade. Score differences clip each move to +/-300 cp first. Report means, gains and harms of 70 cp or more, Stockfish WDL expectation changes and 95% intervals from 20,000 resamples of whole games. The primary quality measure includes all 720 decisions. The other contrasts, splits and material breakdowns are exploratory.

Compare aggregate nodes per elapsed search second, depth, elapsed time and partial iterations alongside move quality. Require the median deadline-stopped time per arm within 1% of budget and at most 2% of its searches beyond 105% of budget. Flag failed timing checks and retain all observations. A positive primary mean supported by WDL, both game splits and a credible speed tradeoff warrants a match review against the practical reference. Uncertain or mixed outcomes require review. This screen cannot estimate Elo or promote a model. No automatic match follows.

## Files and checks

Start.cmd uses the pinned Python interpreter, control.py and the existing independent benchmark.py launcher. The engine and weights live in engine/. Leave this folder and its siblings in place. The local teacher and launcher are referenced by path and digest. Use python -B control.py check for a dry run and python -B selftest.py for simulated trace checks before launch. These checks execute no searches. The actual job preserves raw search iterations, moves, grading traces, per-lane replay checks, logs, decisions.csv, SUMMARY.json and Report.txt in evidence/. Verification replays board histories and checks recorded results without repeating nondeterministic timed searches.

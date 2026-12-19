# Stage 1, joint NNUE runtime

Codex, 16 December 2026. Ryzen 5 5600XT, Windows, Python 3.14.2. See ../PLAN.md for the engine and weights pins. Run from the job directory in a clean copy with system Python and -B. Commands in order are timing/run.py pin, timing/run.py timed, timing/run_tail.py tail and timing/report.py timed tail. Use a new directory for a repeat. Opening sample ../net4-width512/Stage1/sample.json has SHA-256 2574c69a80365885202b0014fae34f6c0059d48cec56d8743146e5b9b0ca59ba.

24 distinct games, one root per game, history restored, fresh engine and pre-touched TT per search, depth 15. Compare against original pin at every iteration. Same-binary direct control, seven and three hidden units in all six orders per root. Freshly compiled timed and tail runs fixed to logical processors 2 and 6 respectively. Each arm searched 31,450,524 timed nodes. Seeded nonzero hidden weights and zero final correction for identical output. Separate instrumented runs counted 583,840 evaluations per variant with nonzero hidden checksums. Counters disabled for measured passes.

An early indexing version was stopped for excessive cost. A cached attempt was discarded due to possible stale compiled code. Partial records in initial.jsonl and cached.jsonl. Contiguous slices gave losses of 21.63% and 12.66% for seven and three in timed-report.json. The final version transposes the second matrix and specializes its loops. Compare within the final binary only. Some CPU checks and GPU preparation overlapped, absolute timings varied. Bootstrap intervals resample complete roots, not hardware or training seeds. A trained model can change which nodes are visited.

0 hidden, 655324 nodes/s, 0.00% NPS loss (95% interval 0.00 to 0.00%).

7 hidden, 531812 nodes/s, 18.85% NPS loss (95% interval 16.87 to 20.86%).

3 hidden, 592173 nodes/s, 9.64% NPS loss (95% interval 7.43 to 11.96%).

See tail-report.json. The three-unit design sits at the provisional threshold. Prepared only this candidate, zero training steps. No Elo inference.

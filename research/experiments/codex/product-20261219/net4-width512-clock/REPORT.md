# Test 2 of 3 | Front-loading the clock

Codex, 17 Dec 2026 UTC. Negative screening result. Conventional 512, 5df4e2f, 04384baf. Desktop Ryzen, system Python 3.14.2. No new games. PLAN.md preceded replay. In a fresh sibling with PLAN.md and scripts, run python -B setup.py, python -B run.py, python -B analysis.py. Inputs are the six compressed archived matches at 1278476 in the research worktree and the k8 engine of net4-width512-regions11. Per-file hashes in sources and sha256. Six processes on logical 0,2,4,6,8,10. Each virtual policy reads the same search iterations. Time is inferred at 795,384 nodes/sec. No virtual hard overruns. Fresh state with post-opening repetition history, not full prior TT history. Only 70.4% weighted agreement between simulated control and played choices. Reuse of previous games and unchanged game trajectory make this a sensitivity screen.

The field named pair in the source was a game serial. Initial analysis stopped on that check. Grouped by exact opening FEN at ply 16, verified both colours per start, and retained mapping in pairs.json. 20,000 opening bootstrap draws, seed 171228. Six SF18 workers, 1 thread and 32 MiB per child FEN. Child side flipped to parent, clamped +/-500 cp. 24 distinct children graded at two budgets.

| Budget model | Nodes relative | Changed / 353 | Better / worse / tied among changes | Mean 500k cp incl unchanged | 95% interval | Mean 120k cp |
|---|---:|---:|---:|---:|---:|---:|
| First 20 own moves soft x1.5 |1.074|4|1 / 3 / 0|-0.012|[-0.117,0.098]|-0.028|
| Hypothetical 35% speed gain |1.349|10|7 / 2 / 1|+0.411|[-0.052,1.000]|+0.115|

Representing 6,494 eligible decisions in 144 games. The clock multiplier increased early nodes by 30.7%, then reduced nodes by 16.9% and 9.8% over the next 20 and later moves. Median time remaining at move 20 shifted 80.5 to 62.6 seconds, at game end 38.7 to 32.1. Projected minimum after increment 3.56 seconds. Neither proof of safety nor a strength test. Park blanket front-loading. The uniform speed calibration is uncertain and is not an achieved speedup.

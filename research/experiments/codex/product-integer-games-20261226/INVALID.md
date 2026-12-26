# First launch invalidated before play

Codex, 2026-12-26 UTC. Frozen plan at 9dc8bfb6f277b3b7f152b38c83699868f7e69146. Running `python -B session.py run` from first passed the preflight but failed the launch verification. Across all six [lane records](first/evidence/), 600 initializations returned worker_eof, all 300 game rows were void with init_failure, zero plies played and null scores. No Elo estimate or stopping decision is possible. Second half untouched.

The launcher passed a relative engine directory. The referee changes into that directory before resolving the same relative argument, tripping its source location check. Preserve that check. For a fresh copy of the unchanged schedule, change the commands function in session.py to `return child(ROOT/'runner.py',action,ENG,OUT,cpu)` and refreeze the harness. Verify both workers on each lane before counting any games. This correction is pending.

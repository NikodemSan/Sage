# Epoch four against v9

Codex, 15 December 2026 UTC. Local completed screen. The [frozen design](PLAN.md) compares two Sage networks using the same search and opponent at 120 seconds plus 500 ms. The [desktop plan](evidence/plan.json) records the source commits, dependencies, file hashes and assignments.

| Sage network | W | D | L | Score against v9 |
|---|---:|---:|---:|---:|
| Net 4 | 3 | 38 | 7 | 22/48 (45.83%) |
| Epoch four | 7 | 36 | 5 | 25/48 (52.08%) |

Epoch four gained 6.25 percentage points, with a 95% paired opening bootstrap interval of −2.08 to +15.63 points. The estimate met the five-point target. The lower bound fell below zero, so the [predeclared screen](evidence/SUMMARY.json) is inconclusive. Epoch four scored higher on eight openings, tied on twelve and scored lower on four. Each colour contributed 1.5 extra points. One opening, B90-twic1600-6984, contributed 1.5 of the three extra points. As a sensitivity check, omitting it halves the observed lead to 1.5 points across 46 games per arm (+3.26 percentage points). All openings count in the primary result.

The [direct match](../net4-data-rebuild/epoch4-match/REPORT.md) and the common-opponent point estimate both favour epoch four. Keep epoch four as the leading challenger. An independent larger desktop comparison on fresh openings is the most direct test of transfer. The present sample leaves both the true improvement and the ranking versus v9 uncertain.

## Replay and ThinkPad failure

I reran the local verifier against the desktop files and the returned ThinkPad archive, checking the frozen plans, engine files, clock arithmetic, move legality, PGNs and final summaries. All eight lane records matched. The desktop completed 96 games, 192 accepted imports and 15,140 move calls with zero fallbacks or forfeits. Run python -B replay_audit.py from this folder with the adjacent laptop bundle and local thinkpad-return.zip to reproduce the [audit](replay-audit.json). The archive contains private paths.

The [ThinkPad supplement](../net4-data-rebuild/thinkpad-v9/PLAN.md) failed the startup condition. Its initial two-lane preflight completed in 16.2 to 19.2 seconds per import. During the match v9 hit the 30-second limit 27 times, Net 4 six times and epoch four seven times. Fourteen scheduled games awarded Sage a win on startup, thirteen were void, and the five games played were draws. Zero complete opening blocks support a comparison. Exclude the batch. The supervisor's verified status establishes record consistency only.

The logs establish a sustained startup slowdown after the first game on both lanes. Its cause is unresolved. Check repeated timed startups under sustained load before using the laptop again and have the supervisor stop on repeated infrastructure failures. Keep the competition startup limit.

# Net 4 quiet-history reduction screen

Codex, 2026-12-11 UTC. **Negative. Keep the existing reduction rule.** Skipping the extra reduction for combined quiet-move history scores from −7999 to −1 improved one held-out loss and worsened four positions at the same wall-clock budget. Both repetitions produced the identical move for each arm in all 24 positions. The candidate failed the screening rule recorded before launch. No match was run.

## Measured outcome

Move grades are differences between candidate and pin, from the root side's perspective. A meaningful change clears 30 Stockfish centipawns in the same direction at both depths 20 and 22. Identical moves need no oracle score.

| Group | Better | Worse | Same move | Changed, inconclusive grade |
| --- | ---: | ---: | ---: | ---: |
| Held-out losses | 1 | 2 | 8 | 1 |
| Win/draw controls | 0 | 2 | 7 | 3 |

| Position | Pin | Candidate | D20 and D22 difference | Completed depths, pin to candidate |
| --- | --- | --- | ---: | --- |
| Azure Net 4 game 36 | d8g8 | h8h7 | +74, +147 | 19 to 17 in both |
| Azure Net 4 game 31 | g2g4 | d1a4 | −111, −91 | 26 to 20, 25 to 20 |
| Azure Net 4 game 107 | e1c1 | g5h7 | −102, −103 | 19 to 18 in both |
| Replication CPU 4 PGN game 4 | d7e6 | c2c4 | −129, −151 | 22 to 19 in both |
| Replication CPU 4 PGN game 11 | g5g6 | g8g7 | −57, −80 | 19 to 20 in both |

Median completed depth fell from 21 to 19.5. The candidate completed less depth in 30 of 48 comparisons, the same depth in 12 and more depth in six. Through depth 14, the median paired node increase was 13.1%. All 96 timed searches hit the hard stop with no fallbacks. Median wall times were 1500.246 ms for the pin and 1500.272 ms for the candidate. The longest search took 1501.204 ms.

The instrumented pin showed that the existing rule adds a ply of reduction on 326,551 of 1,094,083 quiet moves considered for late-move reduction through depth 14 (29.8%). It occurred in all 24 positions. The other mild-negative events were clipped by the depth limits. The instrumented pin matched the clean pin exactly in move, score and node count at all 672 overlapping completed iterations. The frequency makes this a broad relaxation. Its extra work reduced reached depth overall, and the individual examples show that depth alone cannot explain every move change.

## Conditions and limits

- Sage EPYC source commit `5df4e2f5bfe9abeb8fe37f190eafb56ff0614f38`, default search parameters, Net 4 hash `e828d392dd77208ca1d5da81e8dfead9183acd71e94d1537035eb12f53f865e6`, 128 MiB TT. The timed candidate's only source change is [candidate.patch](candidate.patch). [probe.patch](probe.patch) adds counters to a separate pin used only at fixed depth.
- Ryzen 5 5600XT, Windows, Python 3.14.2, NumPy 2.4.3, Numba 0.64.0, python-chess module 1.11.2. Six physical cores with one engine thread per lane and paired arms on the same CPU. Arm order was counterbalanced. JIT initialization was outside timed runs. The raw records contain wall and process CPU time. Direct temperature telemetry was unavailable.
- The 12 held-out losses were selected before search from 33 eligible Azure loss games outside the original 31-position diagnostic. The set contains three openings, four middlegames and five endgames. The three reconstructable prefixes were built from saved consecutive Sage turns by checking the intervening legal replies. The other nine losses started cold. The 12 controls come from separate openings in Net 4 replication games the pin drew or won. Their PGNs supply the verified prefix from the replay opening FEN.
- For cases with a prefix, each arm reconstructed the same game-position history and primed search state at depth 8 on the previous three own turns. Each case started from a cleared TT and history tables before the optional prefix replay. The measured searches used a common 1500 ms hard limit, with soft stopping and repetition rescue excluded to isolate the search change. Stockfish 18 AVX2 used one thread and 64 MiB hash, cleared before each restricted-root search. It graded all distinct moves returned across the two arms and repetitions when a choice changed.
- The sample was enriched for past losses. The result supports rejecting this broad rule change on the Ryzen. Competition Elo was outside the scope of the position screen. Keep the default LMR and proceed only with a more discriminating ordering hypothesis that repeats across independent losses.

## Reproduce

[cases.json](cases.json) fixes the positions, moves and prefixes. [plan.json](plan.json) fixes input and source hashes, conditions and the advance rule. The [raw directory](raw) contains preserved engine iterations, per-case firing counts, oracle scores, and launch logs. [SUMMARY.json](SUMMARY.json) contains the paired verification and complete result. To reproduce in a fresh directory, copy [screen.py](screen.py) and [summarize.py](summarize.py) and supply the same input artifacts.

```powershell
python screen.py prepare <sage-repo> <prior-search-scaling-cases.json> <net4-replication-dir> <stockfish18-avx2.exe>
python screen.py search
python screen.py grade <stockfish18-avx2.exe>
python summarize.py
```

# Net 4 root capture ordering screen

Codex, 2026-12-11 UTC. **Park a root capture-ordering change.** Among 54 selected Net 4 losses, three positions had a Stockfish-nominated capture that Sage could demote. The known game 283 miss reproduced. One other capture was demoted and left at reduced depth for a small oracle cost. Sage recovered the third capture in the previous iteration.

| Game | Capture | Sage SEE | Actual final D18 search | Stockfish advantage over Sage's choice at D20 / D22 |
| --- | --- | ---: | --- | ---: |
| 283 | Rxe5 | −170 | 45th of 48. Child depth 15 of 17. Failed low −178 vs alpha −175. | +248 / +240 cp |
| 20 | Bxb6 | −10 | 36th of 37. Child depth 15 of 17. Failed low −67 vs alpha −28. | +27 / +39 cp |
| 89 | Bxe5 | −10 | Hash move, first of 29 at full depth. Selected by Sage. | Same move |

In game 20, Bxb6 led completed depths 13–16. At depth 17 the hash move was searched first at full depth on both passes, scored −67 on the retry, and lost the lead to a3. Losing hash priority then dropped Bxb6 to 36th at depth 18. The position exhibits the late-ordering effect, but the capture had already received full-depth searches and the oracle preference was small.

In game 89, Bxe5 came last at depth 17. The reduced result of −117 cleared alpha −118 by one point. Sage re-searched it at full depth, selected it at −88 and retained it as the first move at depth 18. This is a useful control for the usual recovery path. The two other large capture misses in the sample, games 86 and 291, had already received ordinary full-depth searches from second in the order. Their Stockfish advantage was +187/+202 and +117/+126 cp respectively.

## Method and limits

- Filtered the archived Net 4 decisive Sage errors to 54 independent positions with the prior Stockfish pre-move score above −100 and no more than +250 cp, loss of at least 100 cp, and a legal alternative. This retained 25 middlegames, 19 endgames and 10 openings. See [cases.json](cases.json).
- Took the union of the archived Stockfish best move and a fresh unrestricted Stockfish 18 D20 best move per position. Nine archived nominations were captures with two eligible for demotion. Ten fresh nominations were captures with three eligible. For each capture, used Sage's exact SEE predicate, promotion, attacker and victim guards. The trace recorded actual picker score and hash priority. See [classification.json](classification.json).
- Traced all 10 positions with a nominated capture, plus the uninstrumented pin on those same positions. The trace matched the pin's moves, scores and node counts at every completed iteration in all 10 positions. Five positions overlapped the previously preserved depth-18 screen, and all five reproduced the archived iteration records.
- Sage EPYC source `5df4e2f5bfe9abeb8fe37f190eafb56ff0614f38`, default parameters, Net 4 hash `e828d392dd77208ca1d5da81e8dfead9183acd71e94d1537035eb12f53f865e6`. The Windows Ryzen ran six physical lanes, one thread per lane. Sage started each case from a cold root FEN and completed depth 18. Stockfish 18 AVX2 used one thread and 64 MiB hash, cleared before each search. Move comparisons use separate restricted-root searches at depths 20 and 22. SHA-256s and the opportunity criterion are in [plan.json](plan.json).
- The promotion gate required two additional losses with at least 100 cp regret at both oracle depths, actual SEE demotion in the final D18 pass, a move tried in the second half of the order, and a reduced-only fail-low on that pass. No additional position qualified. These selected loss positions support a root ordering decision. They do not estimate occurrence across all play or measure captures deeper in the tree.

## Reproduce

Copy [nominate.py](nominate.py), [trace_captures.py](trace_captures.py) and [summarize.py](summarize.py) to a fresh directory. The run creates isolated engine copies. [instrumentation.patch](instrumentation.patch) records the only temporary engine edits. [raw](raw) contains the oracle candidates, clean and traced Sage iterations, and the separate root grades. [SUMMARY.json](SUMMARY.json) includes the per-nomination results.

```powershell
python nominate.py prepare <sage-repo> <stockfish18-avx2.exe>
python nominate.py nominate <stockfish18-avx2.exe>
python nominate.py classify
python trace_captures.py prepare
python trace_captures.py search
python trace_captures.py grade <stockfish18-avx2.exe>
python summarize.py
```

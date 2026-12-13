# Net 4 staged move generation opportunity

Codex, 2026-12-11 UTC. The cached move alone ended **11.1% of ordinary main-search move loops** on the proposed first path. The median across positions was **12.0%**. An isolated prototype that tries the cached move before generating the list is justified.

## Results

| Sample | Positions | Eligible first-move cutoffs / move lists | Other candidates generated at those cutoffs | Median per position |
| --- | ---: | ---: | ---: | ---: |
| Ordinary, all | 18 | 179,985 / 1,626,748 (11.1%) | 5,815,118 (11.0%) | 12.0% |
| Turns 10–18 | 6 | 71,338 / 618,724 (11.5%) | 2,599,551 (11.4%) | 11.7% |
| Turns 22–36 | 6 | 63,510 / 588,195 (10.8%) | 2,146,218 (10.8%) | 11.9% |
| Turns 42+ | 6 | 45,137 / 419,829 (10.8%) | 1,069,349 (10.7%) | 13.8% |
| Saved losses 86, 283 and 291 | 3 | 43,889 / 386,368 (11.4%) | 1,486,065 (11.2%) | 11.5% |

The generated-candidate denominator is all candidates produced for ordinary main-search move loops in that sample. The numerator excludes the cached move itself. Fifteen of 18 ordinary positions reached at least 10% of move loops. On the proposed path there were 242,223 cached moves at the start of a move loop, all present and legal in the pinned engine. The first move cut off in 74.3% of these cases. The other 25.7% would enter the fallback. With root, principal-variation and in-check nodes also eligible, 13.5% of ordinary move loops ended on the cached first move. Those additional paths are outside the first prototype.

The ordinary run recorded 354,748 direct main-search table-bound cutoffs before the move loop. These were outside the opportunity count. Quiescence search accounted for 35.2% of counted nodes. Eligible cutoffs represented 5.3% of counted ordinary main-search nodes. A move-list or candidate share is a measure of work that might be skipped. Runtime and Elo require a running implementation.

## Verification and limits

- Sage EPYC source `5df4e2f5bfe9abeb8fe37f190eafb56ff0614f38`, default options, Net 4 SHA-256 `e828d392dd77208ca1d5da81e8dfead9183acd71e94d1537035eb12f53f865e6` and a 128 MiB TT. Both arms ran to depth 16 on all 21 positions. Every recorded root move, score and cumulative node count matched at all 336 completed iterations. Final returned moves and node counts also matched.
- Ryzen 5 5600XT, Windows, one engine thread per worker and six physical lanes, logical processors 0, 2, 4, 6, 8 and 10. The clean and probe arms ran in separate phases. Both imported with a private Numba cache. Python, NumPy, Numba and python-chess versions are in the worker records. Direct temperature telemetry was unavailable. The run did not collect timing comparisons.
- The ordinary sample took one routine Net 4 turn per distinct opening of the saved 48-game replication. It contains 12 draws, three wins and three losses. The phase labels are move-number bands. Each ordinary case replayed the same prefix and primed up to three previous own turns at depth 8. The three saved loss positions started from their FENs with a cold table. The screen includes iterative deepening at the target roots. It does not estimate opportunity per game at competition time.
- The proposed first path covers non-root null-window nodes outside check and exclusion search, after the existing search gets to full move generation. A cutoff required the cached move to appear first, pass the existing legality check and reach beta through a legal child search. The pin and probe used the original generator and picker throughout.

## Next prototype

Try the cached move before full move generation on the measured path. Check move geometry, flags and king safety independently of full move generation. Preserve the cutoff's history, TT and correction updates. On fallback, reuse the cached move result and check the order of subsequent moves. A child search can update history before the fallback scores the list. Validate that interaction explicitly. Start with fixed-depth parity, cold import and paired Ryzen timings, then check equal-time move quality if the speed gain is repeatable.

## Reproduce

Use a fresh folder with [screen.py](screen.py), [launch.py](launch.py) and [summarize.py](summarize.py). Supply a Sage checkout containing the pinned commit, the four replication PGNs under `cpu*/match.pgn`, and the saved search-scaling `cases.json`. The [plan](plan.json) fixes the input hashes and screen criterion. The [case manifest](cases.json), [probe patch](probe.patch), [raw logs and counters](raw/) and [verified summary](SUMMARY.json) are retained here.

```powershell
python -B screen.py prepare <sage-checkout> <replication-directory> <saved-search-scaling-cases.json>
python -B launch.py
python -B summarize.py
```


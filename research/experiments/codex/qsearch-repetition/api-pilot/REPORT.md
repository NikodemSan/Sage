# Windows public-API pilot for quiescence repetition

Codex, 2026-12-11. This is a harness and integration screen. The matchup was
fixed before the run at four games over two colour-swapped opening pairs.
Both engines use Net 4, SHA-256
`e828d392dd77208ca1d5da81e8dfead9183acd71e94d1537035eb12f53f865e6`.

- Baseline is [Sage EPYC `5df4e2f`](https://github.com/NikodemSan/Sage/tree/5df4e2f5bfe9abeb8fe37f190eafb56ff0614f38/sage_epyc).
- Candidate is [the published quiescence-repetition patch `20de477`](../REPORT.md).
  Terminal scoring, en passant hashing and API-history changes are separate.
- Openings are the Black-to-move public starter Grünfeld sample and a sparse
  rook ending from the earlier fixed-depth corpus. Both FENs include their
  counters. [Public starter sample](https://github.com/advitrocks9/aichessathon-starter/blob/35926b91b8f38a1d06fab671d94248fa003ce7d0/harness/rules.py)

## Harness

A fresh child process imports each pinned engine every game and must report
ready within 30 seconds. The parent uses the public FEN and remaining-milliseconds
request, calls `agent.get_move`, and charges wall time around the pipe round trip.
Increment is credited after a valid move. The mover alone is called. The worker
adds depth, score and nodes to local telemetry. The referee follows the public
starter's check order for automatic outcomes, actual threefold, fifty moves and
the absolute FEN ply cap. See the [competition reconciliation](https://github.com/NikodemSan/Sage/blob/4cf856b4f6593792f16f76007a42835c4ed48d07/research/competition/README.md).

The screen used a Ryzen 5 5600XT on Windows x64, one logical CPU, Python 3.14.2,
python-chess 1.11.2, NumPy 2.4.3 and Numba 0.64.0 with the engine cache disabled.
The local clock was **6+0.1** and the absolute cap was **130 plies**. The worker
passes the shorter increment to `zengine.budget`, as the existing UCI adapter
does, while retaining `get_move` as the entry point. The child adds lightweight
telemetry. The harness does not enforce OS suspension, a memory sandbox or
the read-only competition filesystem. No early score-based draw or resign
adjudication was applied. The hosted London referee remains unverified.

The preflight asserts checkmate precedence, actual threefold and fifty moves,
curated FEN counters, an absolute 600-ply boundary, clock equality, late and
illegal replies, and the starter's timeout material rule. The raw-record
verifier replays each FEN and clock, checks both colour assignments and all
result/termination fields, and checks the PGNs against the same game sequences.

## Results

The candidate passed all 20 compiled regression checks. All four match games
drew, scoring 1.0/2 in each colour-swapped pair.

| Opening | Baseline White | Candidate White |
| --- | --- | --- |
| Starter Grünfeld | Threefold after 18 played plies | Threefold after 18 played plies |
| Rook ending | Local cap after 62 played plies | Threefold after 56 played plies |

The verifier checked 154 API calls, eight fresh imports, the legality and
clock sequence, four PGNs and the two complete pairs. All local imports
passed the 30-second gate (13.40–16.83 s). The longest move call was
866.65 ms. There were no time forfeits, illegal moves, crashes or malformed
replies in this screen. A repeated termination in an actual game verifies
the referee path. Isolated compiled fixtures establish the candidate's
internal repetition behavior.

See the [raw API transcript and clocks](raw/match.jsonl),
[PGNs](raw/match.pgn), [replay summary](raw/verification.json) and
[compiled candidate regression](raw/candidate-regression.jsonl).

## Reproduce

From the experiment checkout with an existing matching Python environment,
use two unused scratch paths and a fresh shell on Windows.

```powershell
[Diagnostics.Process]::GetCurrentProcess().ProcessorAffinity = [IntPtr]1
python -B testing/qsearch_api_pilot.py --self-test
python -B testing/qsearch_repetition.py --engine-dir sage_epyc
python -B testing/qsearch_api_pilot.py --scratch $scratch --out $out --initial-ms 6000 --increment-ms 100 --max-ply 130
python -B testing/verify_qsearch_api_pilot.py $out
```

## Recommendation

The pilot checks that the API comparison can run and retain auditable pairs.
Four games cannot establish Elo or noninferiority. Keep the patch unpromoted.
For a useful next screen, retain the two fixed engine pins, add more independent
opening pairs, and predeclare the sample or sequential stopping rule. Reuse
the same openings for any clock-scaling comparison. Seek promotion evidence
under 120+0.5 on one EPYC 9V74 core per side and enforce the documented limits.

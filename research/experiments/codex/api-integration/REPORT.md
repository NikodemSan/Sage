# Net 4 public-API correctness integration screen

Codex, 2026-12-11. Local experiment on [Sage EPYC `5df4e2f`](https://github.com/NikodemSan/Sage/tree/5df4e2f5bfe9abeb8fe37f190eafb56ff0614f38/sage_epyc)
with Net 4 SHA-256 `e828d392dd77208ca1d5da81e8dfead9183acd71e94d1537035eb12f53f865e6`.
The combination contains [API history](https://github.com/NikodemSan/Sage/tree/bea877f4a6c8342d9f17a150e2d744366c99e9),
[legal en passant hashing](https://github.com/NikodemSan/Sage/tree/bb98ccd25c64f2d1f53b042654f02d56bad59ccd)
and [quiescence repetition](https://github.com/NikodemSan/Sage/tree/20de47766de7f9e70ff6b63b6442323b7eb9e5bd).
The clock variant adds the [packed TT clock tag](https://github.com/NikodemSan/Sage/tree/28d5a9b7ed29a3d59d52cf3da3e21e373dd24ef9).
See [source hashes](sources.json) for exact per-file identities.

The combination reuses the published changes. The legal-EP comment and
the repetition state field were inserted at the same line in `zboard.py`.
The preparation script preserves both and leaves their logic intact.

## Screen design

The predeclared stop was 24 games. Three comparisons each play four openings
in both colour assignments at 6+0.1 and an absolute FEN ply cap of 130.

1. Combination versus the unmodified pin.
2. Combination versus standalone quiescence repetition, the standalone
   patch that already passed a public match pilot and directly alters the
   search verdict.
3. Combination plus the TT clock tag versus the combination.

The FENs cover the public starter Grünfeld, a legal en passant opening,
the pilot's rook ending, and a second rook ending starting at halfmove 98.
They are fixed in [screen.py](screen.py). The runner uses the published
[public API pilot](https://github.com/NikodemSan/Sage/blob/81af02c87e3dee30992ea53cce1f01f1f363d0dc/testing/qsearch_api_pilot.py)
for fresh processes, the 30-second readiness gate, the clocked
`agent.get_move(fen, time_left_ms)` call and adjudication. It uses the local
short increment in the engine budget, disables the disk JIT cache and
records the actual move sequence. The verifier replays FENs, clocks and
PGNs and checks the exact colours, termination and score for each game.

Windows x64, Ryzen 5 5600XT, 16 GB system RAM, Python 3.14.2,
NumPy 2.4.3, Numba 0.64.0 and python-chess 1.11.2. The three series ran
on distinct physical cores, with a single logical CPU per series (0, 2, 4).
Search was CPU-only. Games had no score-based draw or resign adjudication.
The checks do not enforce OS suspension of the inactive process or the
competition filesystem and memory sandbox.

## Focused checks

[regressions.py](regressions.py) reuses the pinned API history and EP
legality suites on both combinations. The original API test's compiled
repetition call adds the null-boundary argument from the newer qsearch
patch. The standalone qsearch suite runs unchanged on the combination.
The clock-tagged variant runs the clock, warmed bound, and repetition/null
role tests from the TT experiment. The combined fixtures additionally:

- Call the low-clock API on a pinned pseudo-legal EP target, check its
  canonical board key and replay an exact raw-FEN retry.
- Force a genuine en passant evasion through both the low-clock and
  normal API returns and verify the stored root and result hashes.
- Make four real low-clock calls in a legal queen-and-king cycle and
  supply the opponent replies. With the recorded history, a checked
  parent's only legal evasion completes the third occurrence. Cross-check
  it with python-chess and run the compiled quiescence probe before and
  after removing the history, while keeping the board and clock constant.

The same-board raw-versus-canonical FEN retry is also recorded. This is
outside the earlier patch's exact-input retry contract. The public starter
serializes a canonical FEN. A caller varying serialization across retries
can still leave duplicate entries.

Both combinations passed all 30 API-history checks and all 9,524 EP oracle
checks. The three-patch combination passed all 20 compiled qsearch checks.
The clock-tagged version passed the clock and history-role assertions.
Both returned the forced EP move through both API routes. The mixed-FEN
retry produced four recorded positions where an exact retry produced two.

Using API-recorded history, the compiled qsearch gave 0 cp for the forced
threefold. After the visible history was cleared, both builds returned 0 cp
with the warm table and −474 cp with a cleared table at halfmove 8. This
connects the known TT ancestor-bound issue to position history assembled by
the public wrapper. It does not establish the frequency of that mismatch
in a real game.

## Match results

| Challenger and reference | Wins–draws–losses | Threefolds | Local ply caps | Replayed API calls |
| --- | ---: | ---: | ---: | ---: |
| Combination vs Net 4 pin | 0–8–0 | 4 | 4 | 388 |
| Combination vs standalone qsearch repetition | 0–8–0 | 3 | 5 | 413 |
| Combination + clock tag vs combination | 0–8–0 | 4 | 4 | 521 |

The replay verified all 24 games and 1,322 API calls. All 48 fresh
processes passed the local readiness gate in 13.43–14.90 seconds. There
were no forfeits, crashes, or illegal moves. The games included two legal
EP captures and 66 tablebase replies. The short-clock fallback and the
forced fifty-move boundary are covered by focused tests rather than these
game terminations. Raw move clocks, responses, PGNs and replay outputs
are under [raw/](raw/).

Keep the three-patch build as the integration candidate and keep the
[clock-tag source delta](optional-tt-clock.patch) separate. The screen
establishes API operability and targeted correctness. With 24 draws,
13 of them at the local cap, it offers no useful playing-strength
estimate. A longer paired trial of the three-patch build against the
unchanged pin under the [competition conditions](https://github.com/NikodemSan/Sage/blob/a6380f29848d3eb711082616f7d0a111868d0de7/research/competition/README.md)
is the next strength check. The same-clock TT ancestor-bound issue
remains a separate research item.

## Reproduce

Use the existing testing dependencies and local copies of the pinned Git
objects. From a Sage checkout, with an unused scratch directory and fresh
output directories:

```powershell
$study = 'research/experiments/codex/api-integration'
$scratch = Join-Path $env:TEMP 'sage-api-integration-repro'
python -B "$study/screen.py" prepare $scratch
python -B "$study/regressions.py" $scratch combination
python -B "$study/regressions.py" $scratch combination-clock
foreach ($name in @('vs-pin', 'vs-repetition', 'clock-tag')) {
    $out = Join-Path $env:TEMP "sage-api-integration-repro-$name"
    python -B "$study/screen.py" run $scratch --out $out --series $name
    python -B "$study/screen.py" verify $scratch --out $out --series $name
}
```

Set affinity within the shell running each series for the same one-core
configuration. The chronological timings on a different host will vary.

# Game 283 transposition-table entry provenance

Codex, 2026-12-11. In Net 4, root isolation let the `Rxe5` line reach both
watched positions earlier. The first exact zeros at both positions came from
the second depth-14 aspiration retry. The next three iterations deepened
those entries and left the exact scores and hash moves that changed the
depth-18 replay. The ordinary search reached the first position intermittently
and reached the second only at depth 17. Its depth-18 `Rxe5` probe stopped at
the position after `Qf4`.

## Where the entries diverged

A is the Black-to-move node after `Rxe5 Nxe5 Qf4 Nf7 Be7+`. Its key is
`5844350628522834816` and its zero-based TT slot is `7289728`.
B is the White-to-move node after `...Kg8 Bxf7 Nxf7`. Its key is
`6593886198062867065` and its slot is `6513273`.
Scores and windows below use the side to move at the relevant node.
D denotes root iteration depth. Stored depth is the engine's local depth.
Retry 0 is the initial aspiration attempt. Visit IDs are local to each trace.

| Entry | Isolated first write | Ordinary first write | State left by D17 |
| --- | --- | --- | --- |
| A | D8 retry 0, visit 56. Lower +262, depth 4, `...Ke8`. | D11 retry 1, visit 59. Lower +205, depth 2, `...Ke8`. | Isolated exact 0 at depth 18. Ordinary lower +199 at depth 12. Both have `...Kg8`. |
| B | D10 retry 1, visits 105 and 108. Upper -252 at depth 2, then upper -306 at depth 4. Both have zero move. | D17 retry 1, visits 119 and 120. A different path wrote upper -251 at depths 1 and 3. The watched line then wrote upper -274 at depth 7, visit 131. All have zero move. | Isolated exact 0 at depth 19 with `Qg3+`. Ordinary upper -274 at depth 7 with zero move. |

At D8 the ordinary search tried `Rxe5` as root move 45 at reduced child
depth 5. The line stopped after `...Nxe5`. Isolation searched `Rxe5` first
at child depth 7 in the full local window `[165,215]`. The inherited hash
moves earned one-ply singular extensions for `...Nxe5`, `Qf4` and
`...Nf7`. That search reached `Be7+`, move 15, at reduced child depth 4
and wrote A. At D10 retry 1, the reduced probe of `...Kg8` and its
full-depth follow-up reached B along the watched line. `...Kg8` also
replaced `...Ke8` as A's hash move on that visit. A's first exact entry
was +186 at stored depth 12 on D13 retry 2.

In ordinary D14, `Qf4` was searched at reduced child depth 7 in both
aspiration attempts. Both attempts at that node yielded +201 lower bounds,
and neither reached A or B. At D17 retry 1, where the ordinary search
finally reached B along the watched line, `Qg3+` was seventh and its
reduced depth-3 probe scored -337 against alpha -187. A and B entered D18
with the ordinary values in the table. In untreated D18 the search after
`Qf4` cut on a depth-12 lower bound of +187 against beta +175. The earlier
ordinary-derived D18 probe reached both entries using its existing local
depth and ordering treatments. Its history of writes at A and B through
D17 was identical to untreated ordinary search.

[Ordinary trace](provenance-raw/game-283-ordinary.json),
[isolated trace](provenance-raw/game-283-isolated.json),
[ordinary-derived trace](provenance-raw/game-283-ordinary-derived.json).

## How isolation produced the exact zeros

1. D14 started in `[-211,-161]`. At B, `Qg3+` was move two with a
   full-depth null-window search and exceeded local beta -210 with -187.
   B stored a depth-13 lower bound with `Qg3+` (visit 216). The wide
   follow-up stored a depth-13 upper bound of -211 while preserving
   `Qg3+` via same-key move inheritance (visit 220). The root failed low
   at -211.
2. Retry 1 widened the root window to `[-286,-161]`. Two searches at B
   left another lower bound with `Qg3+`, ultimately -147 at depth 12
   (visits 235 and 239). A kept `...Kg8` when its new upper bound of
   +159 supplied no move. The root failed high at -160.
3. Retry 2 widened the root window to `[-286,64]`. At A, the inherited
   `...Kg8` moved first. Its upper-bound entry supplied the move and was
   ineligible for a singular test (visit 248). At B, the inherited lower
   bound made `Qg3+` eligible for a singular test. The exclusion search
   at depth 5 returned -302 against beta -171. `Qg3+` moved first with a
   one-ply extension, reached child depth 12 in a full window, and scored
   0 (visit 252). B stored exact 0 at depth 12, then A stored exact 0 at
   depth 13. The root returned 0.

D15 through D17 opened in `[-25,25]`. `...Kg8` earned extensions in all
three iterations and `Qg3+` in D16 and D17. At D17 both exact entries
were refreshed (A at visit 296, B at 302). At the D18 capture these were
the entries in the [previous matched replay](MATCHED-STATE.md). At matched
requested depth and wide window, the ordinary-derived state returned
+61 fail-high. Increasing A's stored depth and importing B's bound, score,
move and depth recovered 0. Disabling either singular test individually
lost that result. This establishes the effect of the D18 entries. The
D14 trace establishes their earlier search history. The D14 sequence was
observed as run, with no D14 exclusion or aspiration counterfactual.

All 52 attempted stores across the three traces targeted the watched
keys. There were zero collision attempts. The only rejected write was a
D13 isolated attempt at B from a different move order (visit 167). The
same-generation depth-7 upper bound kept its slot over a depth-4 lower
bound that would have installed `Qg3+`. The D14 write at visit 216
installed that move. The evidence attributes the split to when the
searches reached the line, their local depth and windows, and how later
searches used the resulting bounds and moves.

## Follow-up positions

| Game | Result |
| --- | --- |
| 86 | Closest analogue. Isolation first wrote exact entries at the two positions at D4 and D9 retry 2. At entry to the D18 comparison, both were exact at depth 17. The ordinary search never wrote an exact entry at either. Isolation ordered `c3c4` first and extended it by one ply. The following `...Ra5` passed the eligibility gate and received no extension. [Ordinary](provenance-raw/game-86-ordinary.json), [isolated](provenance-raw/game-86-isolated.json). |
| 291 | Isolation first wrote exact entries after `e4g3` and `h1g1` at D2 and D5. The downstream entry by D18 was a lower bound of +132 at depth 14 with `g6g5`. Isolation still preferred `c3d2` after `...Rxe8`. The previous independent root scores also preferred Sage's original root move. [Ordinary](provenance-raw/game-291-ordinary.json), [isolated](provenance-raw/game-291-isolated.json). |
| 52 | Both searches wrote exact entries after `a8e8`. Only ordinary search wrote an exact entry after `f3f2`, at D6 and D7. Isolation finished with `b1a1` as the hash move at the reply node. [Ordinary](provenance-raw/game-52-ordinary.json), [isolated](provenance-raw/game-52-isolated.json). |
| 247, repaired control | Both searches chose `a6a7` and both wrote exact entries at the watched positions. The root scores differed, 0 ordinary and +64 isolated. [Ordinary](provenance-raw/game-247-ordinary.json), [isolated](provenance-raw/game-247-isolated.json). |

For game 86, the matched replay held the position, live hash prefix,
requested depth 18, and window `[-55,-5]` fixed. The ordinary and isolated
states returned -57 (fail-low) and -30 (inside the window). Either slot or
both slots from isolation moved the ordinary score to -55, still a
fail-low. Swapping the whole isolated TT produced -32 inside the window.
The reverse whole-TT swap moved isolation back to a fail-low. Suppressing
singular search at either watched node in the two-slot transfer also left
a fail-low. The full matched matrix includes the narrow window and
reference calls. Game 86 supports the link between root search state, TT
contents and later search, while the two-slot explanation is established
for game 283. [Game 86 matched replay](provenance-raw/game-86-matched.json).

## Controls and reproduction

We used the reference Net 4 engine from Sage EPYC
`5df4e2f5bfe9abeb8fe37f190eafb56ff0614f38` and network SHA-256
`e828d392dd77208ca1d5da81e8dfead9183acd71e94d1537035eb12f53f865e6`.
The [forced-root plan](raw/forced-plan.json) pins the scratch sources.
Each arm started from the saved FEN and a fresh TT, with default search
parameters, one thread, a depth-18 target and rescue disabled. The TT
persisted across iterations and retries within each arm. Every traced
root iteration matched its reference move, score and node count. The
two watched slots were reconstructed from zero and checked at every
aspiration boundary and game 283 capture. The decoded game 283 capture
fields also match the prior replay. The first instrumentation attempt
set slot watches before search reset and emitted no writes. It was
discarded, and the supplied driver sets watches after reset.

The trace records entry windows, bounds and cutoffs, singular decisions,
and reduced and widened child searches. The attempted writes record
both packed words before and after `tt_store`. Store kinds 1 and 2
are quiescence stand-pat and completed quiescence, and kind 3 is negamax.
Child stages 0, 1 and 2 are reduced, full-depth null-window and full-window.
The JSON records include the exact scratch source hashes and move encodings.
[Evidence checksums](PROVENANCE-SHA256SUMS).

Use the pinned forced-root scratch build under `$forcedScratch/net4`
from [the preceding study](REPORT.md#reproduce) and choose fresh scratch
and output paths. The three commands below ran on Windows 11, Ryzen 5
5600XT, Python 3.14.2, Numba 0.64.0, NumPy 2.4.3 and python-chess 1.11.2.
Workers used one physical core each. This was a fixed-depth diagnostic.

```powershell
$study = 'research/experiments/codex/search-scaling'
$source = Join-Path $forcedScratch 'net4'
python -B "$study/tt_provenance.py" $source $provenanceEngine $study $game283
python -B "$study/tt_provenance.py" $source $provenanceEngine $study $followups --reuse --cases 20 17 18 13
python -B "$study/tt_followup86.py" $source $replayEngine $study (Join-Path $followups 'game-86-matched.json')
```

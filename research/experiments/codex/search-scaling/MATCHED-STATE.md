# Game 283 matched-window and matched-state replay

Codex, 2026-12-11. At the position after `Rxe5 Nxe5 Qf4 Nf7 Be7+`,
the search window accounts for part of the divergence. At matched
depth 18 and a common window, **two inherited transposition-table
entries were sufficient to recover the draw score**. One affected the
singular extension for `…Kg8`. The other supplied the exact score,
depth and hash move at the later `Qg3+` position. In the successful
replay, suppressing singular search at either position alone lost the
draw score again.

## Captures and matched replay

The [reply trace](REPLY-TRACE.md) identified the line and an ordinary
root search that reaches `Be7+` if `Qf4` is searched at full local depth
and `Be7+` is ordered first. Here **ordinary-derived** refers to that
previously verified probe. The untreated ordinary search stops earlier.
The comparison state came from searching only `Rxe5` at the root.
Both captures were taken at the entry to the same Black-to-move node in
D18. The board, state fields and live hash prefix matched, and both
instrumented runs reproduced every recorded root iteration. We captured
the TT, heuristic arrays, search stack and NNUE accumulators. The replay
restored a fresh copy on every call. Its timer and diagnostic counters
were reset. Reference calls reproduced the original scores.

Scores below are from Black's perspective at the node after `Be7+`.
The root-derived capture originally used requested depth 15 and returned
+175 in the null window `[174,175]`. The isolated capture used requested
depth 18 and returned 0 in `[-25,25]`. All rows below use requested depth
18 and permit null move. The narrow comparison holds the cut-node flag
on in both arms, and the wider comparison holds it off in both arms.

| State supplied to replay | Narrow `[174,175]` | Wide `[-25,25]` |
| --- | ---: | ---: |
| Ordinary-derived state | +175 fail-high | +61 fail-high |
| Isolated state | +131 fail-low | 0 exact within the window |
| Ordinary-derived with isolated TT | +135 fail-low | 0 exact within the window |
| Isolated with ordinary-derived TT | +171 fail-low | +29 fail-high |

The fail-high and fail-low values are bounds. The two broad-state swaps
show that the TT carries enough of the difference to reverse the wider
window's result with every other array held fixed. Swapping only the
entry immediately after `Be7+` returned +51 in the wider replay.
Swapping the correction table or the search stack alone left +61.
Moving the ordinary-derived history tables into the isolated capture
left 0. [Matched matrix and state fingerprints](matched-raw/matched.json)

## The two TT entries

We first imported the isolated entries at the differing slots touched by
the full-TT replay. That reproduced the score and its 4,816 nodes.
Repeated removal of groups of entries found a two-slot subset that still
returned 0. Each slot alone was insufficient. The subset is one
sufficient combination for this replay.

| Position | Ordinary-derived entry | Isolated entry | Sufficient field changes |
| --- | --- | --- | --- |
| After `Be7+` (Black) | Lower +199, depth 12, `Kg8` | Exact 0, depth 18, `Kg8` | Increase stored depth to 18 |
| After `…Kg8 Bxf7 Nxf7` (White) | Upper −274, depth 7, zero move | Exact 0, depth 19, `Qg3+` | Use the exact bound and its score, depth and move |

Across all 64 combinations of the differing field groups in these two
slots, the smallest successful changes were the four groups shown above.
They preserved the original +199 lower bound at the first node. Its
greater depth made `…Kg8` eligible for a singular test. That test searched
the alternatives at depth 9, with beta +161, and returned +139. `…Kg8`
then got an extra ply. At the later node, the depth-19 exact entry returned
0 on the narrow probes. When the search widened the window, the same
entry ordered `Qg3+` first and qualified it for a singular test. With
`Qg3+` excluded, that test returned −318 against beta −36. The main
search extended `Qg3+` and scored it 0. In the ordinary-derived replay,
`Qg3+` was move 13, reduced to child depth 9, and returned −115 in the
null window. It did not get a deeper search.

With those four field groups transplanted, the replay returned 0 in
4,540 nodes. Disabling the singular test only at the `Be7+` position
returned +57. Disabling it only at the `Qg3+` position returned +47.
Both exceeded the same beta +25. This isolates a mechanism for game 283:
earlier searches populated entries that changed extension eligibility,
ordering and which probes could be answered from the table. The transplant
is an intervention on saved state. It provides no evidence that the
ordinary bounds were invalid or that directly changing TT depths would
improve play. It also leaves open how the isolated searches first earned
the exact entries. [Slot and field tests, with search traces](matched-raw/slots.json)

## Reproduce locally

Use the fixed inputs from [the reply trace](REPLY-TRACE.md), including
the forced-root scratch build under `$forcedScratch/net4`. The snapshot
files contain full TT arrays and are regenerated by the capture command.
The evidence retains the capture metadata, source hashes, deterministic
array fingerprints, replay outputs and the selective TT audit. Two
snapshots require about 267 MiB of scratch storage. Windows 11, Ryzen 5
5600XT, Python 3.14.2, Numba 0.64.0 and NumPy 2.4.3. Workers are pinned
to physical cores and use no disk JIT cache.

```powershell
$study = 'research/experiments/codex/search-scaling'
$source = Join-Path $forcedScratch 'net4'
python -B "$study/matched_state.py" capture $source $captureEngine $study $out
python -B "$study/matched_state.py" replay $source $captureEngine $study $out
python -B "$study/matched_state.py" isolate $captureEngine $auditEngine $study $out
```

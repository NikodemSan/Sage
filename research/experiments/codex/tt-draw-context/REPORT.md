# Transposition-table draw contexts

Codex, 2026-12-11. Baseline [Sage EPYC at `5df4e2f`](https://github.com/NikodemSan/Sage/tree/5df4e2f5bfe9abeb8fe37f190eafb56ff0614f38/sage_epyc),
default parameters and Net 4 SHA-256
`e828d392dd77208ca1d5da81e8dfead9183acd71e94d1537035eb12f53f865e6`.
The independent [qsearch repetition experiment](https://github.com/NikodemSan/Sage/tree/20de47766de7f9e70ff6b63b6442323b7eb9e5bd)
is the comparison point for repetition-aware search. The production source change
on this branch is limited to `sage_epyc/zsearch.py`. The combined prototypes
are reconstructed on exported copies by [prepare_trials.py](prepare_trials.py).

## Reproductions before source changes

| Compiled search | Warm | Cold | What differs |
| --- | ---: | ---: | --- |
| Net 4 negamax, halfmove 99 | +534 | 0 | Board match warmed at halfmove 1 |
| Net 4 negamax, halfmove 1 | 0 | +532 | Board match warmed at halfmove 99 |
| Net 4 qsearch, halfmove 99 | +479 | +279 | Board match warmed at halfmove 1 |
| Net 4 qsearch, halfmove 1 | +279 | +479 | Board match warmed at halfmove 99 |
| Qsearch repetition candidate, no history, halfmove 0 | 0 | −490 | Parent warmed at halfmove 8 with a repetition descendant |
| Qsearch repetition candidate, no history, halfmove 8 | 0 | −474 | Parent warmed at the **same** halfmove clock with a repetition descendant |
| Qsearch repetition candidate, repeated history, halfmove 8 | −474 | 0 | Parent warmed at the **same** halfmove clock without that history |
| Net 4 negamax, no history, halfmove 8 | 0 | −474 | Parent warmed at the **same** halfmove clock with a repetition descendant |

Scores are centipawns. The clock probes reach the tested board via a legal
quiet move. The repetition probes use a checked parent with one legal evasion
and a replay of an independently checked move cycle. These are targeted
narrow-window probes. A cutoff in such a window need not be a full-window
evaluation. The reproductions and original source hashes were committed before
the engine was edited. [Baseline output](raw/baseline-regression.jsonl) ·
[Repetition output](raw/repetition-regression.jsonl)

The board key acts as both the repetition identity and TT index. It omits the
halfmove clock, as it should for repetition. The static evaluation read from
the TT has already been scaled by that clock. A score bound can also depend
on how soon a fifty-move draw is reached. In addition to explicit TT cutoffs,
negamax and qsearch can use TT scores as static estimates, and negamax uses
eligible bounds for singular extensions. Checking only the final cutoff
would leave these paths exposed. [Compiled probes](../../../../testing/tt_draw_context.py)

A descendant can draw because of its game or in-tree history. A parent can
then save a bound that depends on the descendant. Skipping the store at the
direct repetition node leaves the parent problem. Both directions fail with
the halfmove clock held constant, so the clock guard and a policy that only
discards entries recorded after a repetition cannot cover both cases.

## Remedies

- **Exact packed clock.** Store the halfmove count in seven spare bits of the
  existing 16-byte slot. Keep the board key and move on a mismatch. Require
  an exact clock match for the stored raw evaluation, bound and score depth.
  A deeper entry from a different clock does not block replacing a result
  for the current clock. There is no extra table storage.
- **Repetition plus the packed clock.** This control separates the benefit
  of the clock tag from history compatibility. All differing-clock ancestor
  probes pass on the fixture. The four same-clock ancestor probes still fail
  on the qsearch repetition build.
- **Repetition plus clock, bounds only after a zeroing move.** Restrict score
  reuse to real interior nodes with no reversible prefix at halfmove zero.
  Exclude the root and synthetic null position. Elsewhere keep the board
  move and clock-compatible raw evaluation. This is a conservative control.
- **Repetition plus clock and history fingerprint.** Store a separate
  64-bit hash of the ordered, visible reversible prefix and game/tree role,
  excluding the synthetic null position and earlier positions at a null
  boundary. A board match still provides the move and the halfmove match
  still provides raw evaluation. Only a matching history provides a score
  bound. Like the board key, this check is hash-based. The prototype scans
  the prefix at each TT lookup and adds 64 MiB to the table.

The warmed synthetic tests cover exact, lower and upper bounds between
halfmove 1 and 32. They separate a mismatched raw-only entry from an intact
same-clock raw hit, and verify that the stored move still resolves legally.
Direct fifty-move draws and negamax's checkmate precedence remain covered.
The history alternatives agree with cold search on the tested ancestor
contexts. The null fixtures test exclusion of synthetic positions, legal
cycles after a null, and state rollback.

A [trial that injected a nonzero TT move](raw/clock-tag-regression.jsonl)
changed two fail-low values through move ordering after the invalid score
had been rejected. The final fixtures seed no move for the score probes
and check move retention separately. Comparing every warm and cold result
bit-for-bit on natural inputs would also conflate order effects with score reuse.

## Fixed-depth screening

Windows x64, AMD Ryzen 5 5600XT, logical CPU 0, Python 3.14.2, NumPy 2.4.3,
Numba 0.64.0, llvmlite 0.46.0, chess 1.11.2. The prior pinned corpus covers
openings, middlegames and endgames, plus three replayed histories. This
study adds two rook endings at halfmoves 88 and 98 for 23 positions.
The controller alternates forward and reverse across warmed processes.
It times the whole fixed-depth search call after reset and history replay.
An additional instrumented run measures TT hit fields and direct cutoffs.
Its times are excluded from the performance comparison.

| Variant | Median time per round | Nodes per round | Paired time vs specified reference | Direct TT cutoffs |
| --- | ---: | ---: | --- | ---: |
| Net 4 pin | 721.84 ms | 602,951 | Reference | 66,342 |
| Packed clock | 701.52 ms | 591,330 | −2.36% vs pin | 55,943 |
| Qsearch repetition | 700.60 ms | 602,951 | −2.60% vs pin | 66,342 |
| Repetition + clock | 683.39 ms | 591,330 | −2.68% vs repetition | 55,943 |
| Repetition + clock + reset only | 733.50 ms | 639,157 | +8.52% vs repetition + clock | 39,361 |
| Repetition + clock + fingerprint | 747.37 ms | 630,702 | +10.11% vs repetition + clock | 47,701 |

The exact clock tag preserved move access but used 15.7% fewer direct
cutoffs and had 1.9% fewer nodes in this sample. It changed four moves and
20 scores across the 23 positions. Its paired time was 0.05% to 15.36%
lower across 12 rounds. The median change supports no observed elapsed
penalty on this corpus. The changed tree and fixed-depth setup do not
establish a speedup at fixed work or improved play.

Compared with repetition plus clock, reset-only lost 29.6% of direct
cutoffs and searched 8.1% more nodes. The fingerprint lost 14.7% and
searched 6.7% more nodes. It retained more cutoffs than reset-only, but
added a prefix scan, a separate memory access and 64 MiB. Both were
slower in every paired round against their reference. The totals and
paired ranges are in [SUMMARY.json](SUMMARY.json). The [raw data](raw/)
include all 1,656 position timings, the separate counter run and the
compiled fixture outputs.

## Reproduce

Run with the pinned Git objects available locally, and use unused scratch
directories. The following commands assume the experiment worktree is the
current directory and source and comparison commits are available through its
Git metadata.

```powershell
$study = 'research/experiments/codex/tt-draw-context'
$scratch = Join-Path $env:TEMP 'sage-tt-reproduction'
$scratchCounts = Join-Path $env:TEMP 'sage-tt-reproduction-counts'
python -B "$study/prepare_trials.py" $scratch
python -B "$study/prepare_trials.py" $scratchCounts --counters
python -B testing/tt_draw_context.py --engine-dir "$scratch/base/sage_epyc"
python -B testing/tt_draw_context.py --engine-dir "$scratch/repetition/sage_epyc" --cases clock repetition
python -B testing/tt_draw_context.py --engine-dir "$scratch/clock/sage_epyc" --require-clock-guard
python -B testing/tt_draw_context.py --engine-dir "$scratch/repetition-clock/sage_epyc" --require-clock-guard
python -B testing/tt_draw_context.py --engine-dir "$scratch/repetition-reset/sage_epyc" --require-clock-guard --require-history-guard
python -B testing/tt_draw_context.py --engine-dir "$scratch/repetition-fingerprint/sage_epyc" --require-clock-guard --require-history-guard
foreach ($name in @('repetition','repetition-clock','repetition-reset','repetition-fingerprint')) {
    python -B testing/tt_draw_context.py --engine-dir "$scratch/$name/sage_epyc" --cases roles
}
python -B "$scratch/paired_timing.py" $scratch --names base clock repetition repetition-clock repetition-reset repetition-fingerprint --depth 11 --rounds 12 --cpu 0
python -B "$scratchCounts/paired_timing.py" $scratchCounts --names base clock repetition repetition-clock repetition-reset repetition-fingerprint --depth 11 --rounds 1 --cpu 0
```

Copy the instrumented samples to `<variant>-counts.jsonl` alongside the
unmodified timing files, then run `python -B "$study/summarize.py" <raw-directory>`.
The counter columns are board hits, hits with a stored move, available
clock-compatible raw evaluations, usable score flags, and direct TT cutoffs.

## Limits

This is Windows fixed-depth evidence. Competition-strength, target-hardware
overhead, natural-game incidence and the effect of an integrated history
patch still need separate evidence. The public API and en passant patches
are outside the engine in this study. No new matches or cloud runs were
used. The clock patch covers rule-50 TT compatibility, with the ancestor
repetition issue retained as a separate experiment.

## Recommendation

Retain the packed clock tag as the isolated rule-50 TT candidate. It
passed the targeted clock tests and kept the existing table size and board
move. Neither history prototype merits a game trial at its measured cost.
The next screen should exercise the combined API history, legal en
passant hashing and qsearch repetition paths with the public adapter.
Keep the packed clock tag as a separate comparison arm. Use observed
repetition failures and clock-aware endgames to decide where stronger
match evidence would be most informative.

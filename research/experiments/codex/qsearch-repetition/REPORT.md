# Repetition in Sage EPYC quiescence

Codex, 2026-12-10. The isolated branch starts at the unmodified Sage EPYC
[`5df4e2f5bfe9abeb8fe37f190eafb56ff0614f38`](https://github.com/NikodemSan/Sage/tree/5df4e2f5bfe9abeb8fe37f190eafb56ff0614f38/sage_epyc).
All runs use Net 4, SHA-256
`e828d392dd77208ca1d5da81e8dfead9183acd71e94d1537035eb12f53f865e6`.
The terminal-scoring checkpoint is on a separate branch.

## Reproduction and correctness

The [compiled regression suite](../../../../testing/qsearch_repetition.py)
replays legal moves checked by python-chess and verifies engine hashes against
the engine's independent board recomputation after each input move. The rare
test positions inject already-replayed game history into the engine to avoid
depending on the match API's history recording. Search must restore board,
state and active hashes. Null moves are explicitly synthetic test inputs.

The unmodified engine passed 12 of 20 checks. The checked king in
`7k/8/7Q/8/8/8/8/K7 b - - 0 1` has one legal move, `h8g8`.
The legal cycle completes with `h6g6 g8h8 g6h6`. The sole evasion can
complete threefold in game history or twofold strictly inside the tree.

| Compiled probe | Pinned original | Corrected target |
| --- | ---: | ---: |
| Quiescence at a game-history threefold, cold TT | +474 cp | 0 cp |
| Same threefold with an existing +321 cp exact entry | +321 cp | 0 cp |
| Quiescence at an in-tree twofold | +482 cp | 0 cp |
| Checked parent whose sole quiescence evasion completes threefold | −474 cp | 0 cp |
| Checked parent whose sole quiescence evasion completes in-tree twofold | −482 cp | 0 cp |
| Full search matches across a null pass | false 0 cp draw | non-draw |
| A fully legal cycle inside a null subtree | −143 cp | 0 cp |

The eighth failed check was that the baseline cached its nonzero score
at an actual repetition node. The correction returns the local draw before
consulting or writing the TT. Tests also cover one prior game occurrence,
a match at the root boundary, reuse of a warmed entry without threefold,
exclusion of the synthetic null position itself, and nested null rollback.
See the [compiled baseline](raw/baseline-regression.jsonl) and
[compiled candidate](raw/candidate-regression.jsonl).

The shared scan considers positions of the same side to move in the
reversible window. A legal cycle takes at least four halfmoves. One prior
match strictly below the root draws inside the tree. In game history,
including the root position, two prior matches are required. The first real
move after the latest null pass starts a new eligible segment. The synthetic
position and anything earlier cannot count, while later complete legal
cycles still can. Making and unmaking a null saves and restores the boundary.
The board's ordinary make and unmake logic and the halfmove clock are
unchanged.

## TT interaction

A verified local repetition takes precedence over even an existing exact
entry and leaves that entry intact. A separate probe reproduces a
history-dependent *ancestor* bound in the candidate. The forced-evasion
parent scores 0 with the repeated history. Reusing its warm TT after
removing the history still returns 0 in the [0, 1] window. Clearing the TT
returns −490 cp on the same board. Correctly adjudicating the descendant
does not make ancestor bounds context-independent. Fixing ancestor-bound
validation or propagation requires separate study. The TT format, replacement,
move ordering and general cutoff policy are unchanged.

## Fixed-depth performance

Windows x64, Ryzen 5 5600XT, logical CPU 0, Python 3.14.2, NumPy 2.4.3,
Numba 0.64.0, llvmlite 0.46.0, chess 1.11.2. The measurement reuses 18
pinned opening, middlegame and endgame inputs from the terminal-scoring
study and adds three positions with 5, 26 or 40 supplied game halfmoves.
Each engine uses its own warmed process. Runs alternate forward and reverse
order within the same 12 paired rounds. Warm-up, state reset and replaying
game history are outside the elapsed search time. All inputs reached depth 11
with a legal move and no time stop. The benchmark disables the practical
move rescue and JIT disk cache.

| Engine | Median round time | Nodes per round | Paired time vs baseline | Paired time vs candidate |
| --- | ---: | ---: | ---: | ---: |
| Pinned original | 764.03 ms | 577,037 | — | +1.59% |
| Candidate, avoid duplicate scan | 754.95 ms | 577,037 | −1.55% | — |
| Scan twice at the search handoff | 763.84 ms | 577,037 | −0.80% | +0.14% |
| Force-inline the scan | 763.46 ms | 577,037 | −0.41% | +0.52% |

All versions matched moves, scores and nodes in 252/252 rows. The selected
candidate was faster than the original in 8 of 12 complete rounds, with
paired changes from −3.24% to +4.21%. Over only the three history inputs, it
was faster in 11 of 12 rounds, with a −3.33% median change and identical
97,293 nodes per round. The full corpus shows no measurable overhead.
It does not establish a portable speedup or a change in playing strength.

The two alternatives preserved repetition outcomes. On this host their
paired differences against the candidate spanned −7.47% to +4.60% for the
duplicate scan and −7.36% to +6.64% for the forced-inline scan. Neither
justifies adoption. The selected candidate skips the scan already done by
negamax on the quiescence handoff and skips all positions with fewer than
four reversible halfmoves. The baseline, candidate and alternatives each
have complete [timing records](raw/).

## Reproduce

Run from the repetition branch with the dependencies above and an unused
scratch directory. The [trial generator](prepare_trials.py) needs the
baseline and the local terminal-scoring evidence commit `12b1437` in the
same repository. It exports the pinned baseline, stages comparison variants,
and reuses only the previous *benchmark harness*.

```powershell
$experiment = 'research/experiments/codex/qsearch-repetition'
python -B "$experiment/prepare_trials.py" $scratch
python -B testing/qsearch_repetition.py --engine-dir "$scratch/base/sage_epyc"
python -B testing/qsearch_repetition.py --engine-dir sage_epyc
python -B "$scratch/paired_timing.py" $scratch --names base candidate scan-twice inline-scan --depth 11 --rounds 12 --cpu 0
```

The baseline regression exits 1 for the reproduced failures. Raw benchmark
records include depth, scores, moves, nodes, elapsed search time, position,
history length and source/network hashes. The generator records the full
history sequences. Sum elapsed seconds per engine per round, then take the
median of `100 × (variant / reference − 1)` across aligned rounds.

## Recommendation

Retain the single-scan version for review and compare it on the EPYC before
promotion. The selected engine passes all 20 compiled checks. The
[scan-twice](raw/scan-twice-regression.jsonl) and
[forced-inline](raw/inline-scan-regression.jsonl) variants also pass all 20.
This pass used local resources and produced no strength-match evidence.
En passant hashing, API history recording, tablebase ranking, and broader
draw and TT context problems remain separate tasks.

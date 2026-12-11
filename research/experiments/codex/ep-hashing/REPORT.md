# Legal en passant hashing

Codex, 2026-12-11. Both variants were built from the pinned, unmodified
[Sage EPYC baseline `5df4e2f`](https://github.com/NikodemSan/Sage/tree/5df4e2f5bfe9abeb8fe37f190eafb56ff0614f38/sage_epyc).
Net 4 (`sf_v4_ft`) SHA-256
`e828d392dd77208ca1d5da81e8dfead9183acd71e94d1537035eb12f53f865e6`.
This branch is independent of the terminal and repetition patches. The
[Claude handoff](https://github.com/NikodemSan/Sage/blob/3d7b77631789f4069dd20bfff40cb7803f593ba7/research/experiments/claude/REPORT.md)
confirms the comparison pin and describes its separate EPYC measurements.

## Reproduction and correction

After `d7d5` in `k3r3/3p4/8/4P3/8/8/8/4K3 b - - 0 1`, the white pawn
on e5 appears able to capture en passant, but moving it opens the e-file
onto its king. In compiled baseline code, adding or removing the d6 target
changed the Zobrist key even though the two positions had identical legal
moves. Incremental and recomputed hashes agreed on that wrong key. The
[audit](https://github.com/NikodemSan/Sage/blob/05105f4bf2a7fc6f715bc2553b6fbf1831881076/research/discovery/codex/REPORT.md)
had identified the same rule violation.

The chosen implementation keeps an en passant target in `ST_EP` only if
at least one capture is legal. It checks this at FEN initialisation and
when making a double pawn push. The probe checks at most two adjacent pawns.
For each candidate it temporarily removes both pawns, places the capturing
pawn on the destination, checks attacks on its king and restores the
three squares. This covers ordinary pins, rank discoveries that need both
pawns removed, and en passant as a legal check evasion. Full hash
recomputation, an ordinary move and a null move can use the canonical
target directly. Unmaking restores the saved target and the previous
active hash. Ordinary non-EP positions need no new attack scan.

The alternative retains the raw target and runs the same exact check at
every hash site. It preserves pseudo-legal candidates in move generation
and rechecks their king safety when relevant. The benchmark generator
recreates it from the retained source.

## Correctness evidence

The [compiled harness](../../../../testing/ep_hash.py) replays legal double
pushes for both colours. It compares the entire legal move set with
python-chess and checks whether removing the target changes position
identity exactly when python-chess finds a legal en passant capture.
The independent oracle is necessary because incremental and recomputed
hashes can agree on the same semantic error. It also compares incremental
hashes with full recomputation and independent FEN initialisation after
ordinary moves, en passant captures and null moves, and checks board, state
and active history restoration on undo.

The unmodified baseline failed seven of 9,530 checks. Six were mirrored
file, rank and diagonal pin fixtures. The seventh was found in seeded
legal play. The retained variant passed 9,524 checks and the stateless
variant passed 9,530. The retained variant generates six fewer illegal
pseudo-moves in the pin fixtures, so it has six fewer rollback checks;
the legal move sets still match. The random suite covered 2,880 positions
and 380 positions with FEN en passant targets. See the
[baseline](raw/baseline.jsonl), [retained variant](raw/canonical.jsonl) and
[alternative](raw/stateless.jsonl) records.

## Search performance

Windows x64, Ryzen 5 5600XT, logical CPU 0, Python 3.14.2, NumPy 2.4.3,
Numba 0.64.0, llvmlite 0.46.0 and python-chess 1.11.2. The prior published
harness provides 18 opening, middlegame and endgame positions. Six additional
positions retain raw FEN en passant targets, covering pins, two candidates
and check evasion. The three engines used separate warmed processes on the
same logical CPU, with forward and reverse order alternating across ten
depth-11 rounds. Each search started from a reset engine, with practical
move rescue and the JIT disk cache disabled. Elapsed times exclude reset
and initialisation.

| Engine | Median round time | Nodes per round | Paired time vs baseline |
| --- | ---: | ---: | ---: |
| Pinned original | 625.57 ms | 550,625 | — |
| Canonical target | 621.01 ms | 553,426 | −0.91% |
| Stateless recheck | 629.29 ms | 550,321 | +0.59% |

The canonical version was faster than the baseline in nine of ten rounds,
with changes from −2.65% to +1.36%. On the 18 ordinary positions it
used the same 479,744 nodes and measured −1.43% paired elapsed time.
Across the six EP fixtures it measured +2.62% and searched 73,682 nodes
versus 70,881 for the original. All best moves matched. Two fixtures
changed node counts only, and the rank pin changed from −374 to −367 cp
with 304 fewer nodes. The stateless variant was 1.50% slower than the
canonical version on the full corpus and faster on the six targeted
fixtures. The variants took different search paths on the targeted FENs,
so that subset does not isolate per-node cost. See the
[raw timing records](raw/).

## Reproduce

Use the dependency versions above and run from the experiment checkout with
an unused scratch directory. The generator needs the pinned baseline and the
published [terminal benchmark harness](https://github.com/NikodemSan/Sage/tree/12b143725a8b1acacd49faffd251a9a90bae7a26).
It does not load either prior patch into this experiment's engines.

```powershell
$experiment = 'research/experiments/codex/ep-hashing'
python -B "$experiment/prepare_trials.py" $scratch
python -B testing/ep_hash.py --engine-dir "$scratch/base/sage_epyc"
python -B testing/ep_hash.py --engine-dir "$scratch/canonical/sage_epyc"
python -B testing/ep_hash.py --engine-dir "$scratch/stateless/sage_epyc"
python -B "$scratch/paired_timing.py" $scratch --names base canonical stateless --depth 11 --rounds 10 --cpu 0
```

The baseline regression exits 1. The raw timing rows include every position,
move, score, node count, search time and source/network hash. Sum elapsed
time by variant and round, then take the median of
`100 × (variant / baseline − 1)` across matched rounds.

## Recommendation

Retain the canonical target approach for review. It avoids redundant
attack checks when removing an existing target and showed no measurable
overall slowdown on this local batch. The trial does not establish a
portable speedup, competition startup or strength. Keep the patch separate
until its promotion is agreed. No EPYC or strength games ran.

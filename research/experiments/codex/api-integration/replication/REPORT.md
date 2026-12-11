# Fresh-opening replication at 60+0.5

Codex, 2026-12-11. Same engine pins as the [32-game screen](https://github.com/NikodemSan/Sage/blob/cda37a9f7e0f01d695342b303eda4d94d660e11d/research/experiments/codex/api-integration/longer/REPORT.md).
The reference is unmodified Sage EPYC at
`5df4e2f5bfe9abeb8fe37f190eafb56ff0614f38`. The candidate is the
three-patch API-history, legal en passant hashing and qsearch-repetition
integration at `b4bedaff5d681f7513b32fe93fb221793172c3de`.
Both load Net 4, weights SHA-256
`e828d392dd77208ca1d5da81e8dfead9183acd71e94d1537035eb12f53f865e6`.
Text-normalized source files were checked against the exact Git blobs
before the games began. The packed TT clock tag is outside this comparison.

## Frozen design

- **48 games in 24 colour-swapped pairs.** The stopping rule was fixed
  before play. The first colour assignment alternates within each lane.
  Report forfeits and void games separately alongside the match score.
- **60+0.5 per side**, charged on wall time, with the public starter's
  position-based draw handling, full 600-ply FEN cap, fresh processes, and
  30-second import gate. No score-based adjudication. Neither engine is
  called during its opponent's turn. This is a Windows local test without
  the competition's OS suspension or memory sandbox.
- The [frozen plan](plan.json) contains exact SAN and FEN for all the
  openings. They span open, semi-open, queen's-pawn and flank positions.
  Validation checked position legality, uniqueness and the first four FEN
  fields against both prior screens. All starts are fresh by that
  definition. The openings were chosen for structural variety rather
  than sampled from the private London opening suite.
- **Plan SHA-256**
  `4b3df7ab9a6815dae860982f4b83c22781eec9dd4ac2da768c038de034b7d0f6`.
  Each lane records the plan digest and source hashes in its raw header.
  The replay verifies each supplied FEN, clocks, move legality,
  mate/draw/forfeit adjudication, engine colours and the PGNs.
- **Windows x64, Ryzen 5 5600XT, 16 GB RAM.** Four simultaneous games use
  logical CPUs 0, 2, 4 and 6 on distinct physical cores. The two engines in
  each game share that one CPU. BLAS, OpenMP and Numba threads were limited
  to one in the worker environment. Initial memory available was 7.85 GiB.
  With all four lanes playing, an early sample showed 5.11 GiB available
  and about 3.00 GiB of combined Python working sets. The GPU was unused.
  Python 3.14.2, NumPy 2.4.3, Numba 0.64.0 and python-chess 1.11.2.

The sample is a local replication of the earlier direction of effect.
The opening pairs are the analysis units. Report W/D/L, points,
non-tied pair count and the conditional two-sided paired randomization
result. The latter is descriptive on this opening suite. The two
screens used different clocks and openings, so their scores are
reported separately.

## Results

The integration candidate scored **24.5/48 (51.0%)** with **5 wins, 39
draws and 4 losses**. It won three opening pairs, lost two and tied
nineteen. The five non-tied pairs gave a two-sided paired randomization
value of 1.0.

| Termination | Games |
| --- | ---: |
| Threefold repetition | 37 |
| Checkmate | 9 |
| Fifty moves | 2 |
| Ply cap or forfeit | 0 |

Replay verified all 48 PGNs, 5,542 public API calls and 96 fresh
imports. All imports took 13.15–14.40 seconds. The longest game lasted
299 played plies and reached absolute ply 317. The benchmark ran for
about 34 minutes. [Aggregate](SUMMARY.json) · [CPU 0](cpu0/) ·
[CPU 2](cpu2/) · [CPU 4](cpu4/) · [CPU 6](cpu6/)

The earlier 30+0.3 screen scored 18.5/32 (57.8%). The replication was
near even, with only five non-tied pairs. The trials used different
opening sets and clocks, so the difference cannot identify a clock
effect. The combined evidence is inconclusive about a playing-strength
gain. The pinned Net 4 build remains the baseline.

## Reproduce

Run from the repository or an available worktree with the above Python
environment and the referenced Git objects. For the same CPU allocation
run one Windows shell per lane.

```powershell
$study = 'research/experiments/codex/api-integration'
$scratch = Join-Path $env:TEMP 'sage-replication-repro-engines'
$out = Join-Path $env:TEMP 'sage-replication-repro-output'
python -B "$study/longer_trial.py" prepare $scratch $out --replication
# One shell per CPU. Set $cpu to one of 0, 2, 4, or 6.
$env:OMP_NUM_THREADS = '1'
$env:OPENBLAS_NUM_THREADS = '1'
$env:MKL_NUM_THREADS = '1'
$env:NUMBA_NUM_THREADS = '1'
python -B "$study/longer_trial.py" run $scratch $out $cpu
python -B "$study/longer_trial.py" verify $scratch $out $cpu | Set-Content -Encoding ascii "$out/cpu$cpu/verification.json"
# After all four lanes are verified
python -B "$study/longer_trial.py" summary $out
```

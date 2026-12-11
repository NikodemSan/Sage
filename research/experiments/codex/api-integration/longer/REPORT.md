# Longer paired public-API screen

Codex, 2026-12-11. This experiment compares [unmodified Sage EPYC `5df4e2f`](https://github.com/NikodemSan/Sage/tree/5df4e2f5bfe9abeb8fe37f190eafb56ff0614f38/sage_epyc)
with the [three-patch integration candidate `b4bedaf`](https://github.com/NikodemSan/Sage/tree/b4bedaff5d681f7513b32fe93fb221793172c3de/sage_epyc).
The candidate adds API history, legal en passant hashing and qsearch
repetition. Both use Net 4 with SHA-256
`e828d392dd77208ca1d5da81e8dfead9183acd71e94d1537035eb12f53f865e6`.
The exported Python sources were compared with the exact source blobs at
the two pinned commits before the games started.

## Frozen design

- **32 games, 16 colour-swapped pairs.** No early strength decision, change
  of openings, or tuning during the sample. Report all engine forfeits
  and void games separately alongside the scores.
- **30+0.3 per side, charged on wall time.** This is a local intermediate
  time control. The prior 6+0.1 screen had 24 draws and 13 at the local
  limit. The new absolute cap is 600 plies beginning from the full FEN.
  The public starter's position-based mate and draw handling applies.
  There is no evaluation-based adjudication.
- **16 opening positions.** Four open games, four semi-open games, four
  queen's-pawn systems, and four flank or asymmetric starts. The suite
  includes quiet and sharp structures, a queenless Berlin, and one exact
  public starter Grünfeld for continuity. The other positions were
  prepared by SAN replay and checked for legal FENs before launch.
  Colours are swapped on identical FENs, and the first colour assignment
  alternates within each lane. The opening selection has no independent
  opening-strength calibration and is separate from the private London
  opening suite.
- **Four games can run concurrently.** A whole game, both engine processes
  included, shares one pinned logical CPU. CPUs 0, 2, 4 and 6 belong to
  distinct physical cores on this six-core Ryzen 5 5600XT, leaving two
  physical cores available for Windows and other work. The host has 16 GB
  RAM. Search is CPU-only. Windows x64, Python 3.14.2, NumPy 2.4.3, Numba
  0.64.0, python-chess 1.11.2. No OS suspension or competition memory
  sandbox is emulated.
- **Preregistered inputs.** [plan.json](plan.json) was written before launch.
  SHA-256 `1bfaee82ba366629516c197825d1088b34632aee3f275825a52b021da9098eaa`.
  Each raw lane header records that digest. The reports use game W/D/L
  and colour-pair points as the units of comparison. A two-sided paired
  sign randomization over non-tied pair margins is descriptive and does
  not supply a promotion or noninferiority test on this selected suite.

## Results

The candidate scored **18.5/32 (57.8%)**, with **6 wins, 25 draws and
1 loss**. It won five opening pairs and tied eleven. The positive pairs
were the Najdorf, Winawer, Queen's Gambit Exchange, main-line Slav and
King's Indian Bayonet. Each was one win and one draw. The two Caro-Kann
games split by colour. Exactly five pairs carried a nonzero margin, with
a two-sided paired randomization value of 0.0625.

| Termination | Games |
| --- | ---: |
| Threefold repetition | 23 |
| Checkmate | 7 |
| Fifty moves | 1 |
| Insufficient material | 1 |
| Ply cap or forfeit | 0 |

The replay verified 3,377 public API calls against the FENs, clocks and
PGNs. All 64 engine imports were accepted in 13.39–14.43 seconds. The
longest game reached absolute ply 233, 213 plies after its supplied FEN.
The longest API call was 4.407 seconds. [Full summary](SUMMARY.json) ·
[CPU 0 raw](cpu0/) · [CPU 2 raw](cpu2/) · [CPU 4 raw](cpu4/) · [CPU 6 raw](cpu6/)

The wider openings and the full cap produced decisive outcomes and allowed
every game to finish under the starter's position-based rules. The local
score favours the combination, with substantial uncertainty from the
five informative pairs and the short clock relative to London. The next
validation should predeclare a larger paired opening suite at the
[competition time control](https://github.com/NikodemSan/Sage/blob/59a20bd74cb93c6ec98db0ac668160e81ed1a50f/research/competition/README.md)
with the same pinned build and opponent. Keep the TT clock fix separate
and the Net 4 pin as reference.

## Reproduce and verify

Run from the repository or an available worktree with the testing
dependencies above. Put the runner from this worktree on disk and use
unused output and scratch directories. A Windows shell per CPU reproduces
the concurrent arrangement.

```powershell
$study = 'research/experiments/codex/api-integration'
$scratch = Join-Path $env:TEMP 'sage-longer-reproduction-engines'
$out = Join-Path $env:TEMP 'sage-longer-reproduction-output'
python -B "$study/longer_trial.py" prepare $scratch $out
# One shell per CPU. Set $cpu to 0, 2, 4, or 6.
python -B "$study/longer_trial.py" run $scratch $out $cpu
python -B "$study/longer_trial.py" verify $scratch $out $cpu | Set-Content -Encoding ascii "$out/cpu$cpu/verification.json"
# After the four lanes have been replayed:
python -B "$study/longer_trial.py" summary $out
```

# Net 4 packed TT halfmove-clock tag at 60+0.5

Codex, 2026-12-11. The tagged build scored **20.5/48 (42.7%)**, with
**3 wins, 35 draws and 10 losses** against the untagged three-patch
integration. It won two opening pairs, lost nine and tied thirteen.
The conditional two-sided paired randomization value was 0.06543.
The direction is unfavorable on this suite. The sample and descriptive
design leave the size and generality of the effect uncertain.

## Frozen comparison

The control is [API history, legal en passant hashing and quiescence
repetition at `b4bedaf`](https://github.com/NikodemSan/Sage/tree/b4bedaff5d681f7513b32fe93fb221793172c3de).
The challenger adds the [published packed TT tag](https://github.com/NikodemSan/Sage/blob/28d5a9b7ed29a3d59d52cf3da3e21e373dd24ef9/research/experiments/codex/tt-draw-context/REPORT.md)
using the integration's existing preparation code. Only `zsearch.py`
differs between the exported engines. Both use Net 4 SHA-256
`e828d392dd77208ca1d5da81e8dfead9183acd71e94d1537035eb12f53f865e6`.
Both prelaunch [regression sets](combination-regressions.jsonl) [passed](combination-clock-regressions.jsonl).
The same-clock repetition-history discrepancy reproduced in both.

The [frozen plan](plan.json) schedules 24 colour-swapped pairs, using
the same openings, lane order, 60+0.5 wall-clock time control and 600-ply
absolute cap as the [published replication](../replication/REPORT.md).
The 48-game stop was fixed before launch. Public API calls, fresh
processes, a 30-second import gate, and position-based draw adjudication
were retained. No score-based adjudication was used. Windows x64,
Ryzen 5 5600XT, 16 GB RAM, Python 3.14.2, NumPy 2.4.3, Numba 0.64.0,
llvmlite 0.46.0 and python-chess 1.11.2. Four single-threaded lanes were
pinned to logical CPUs 0, 2, 4 and 6. This local test did not impose the
competition's memory sandbox or inactive-process suspension.

Plan SHA-256
`1124bac8ed4fb52444560757177826e42ea4e3f1430609d562ba4489e52142b4`.
[Preflight](preflight.json) preserves complete engine file hashes,
runner hashes, environment and launch arguments.

## Results and replay

| Termination | Games |
| --- | ---: |
| Threefold repetition | 28 |
| Checkmate | 13 |
| Fifty-move rule | 5 |
| Insufficient material | 2 |
| Cap, forfeits or voids | 0 |

The detached run took about 38 minutes, measured from launch to the
written summary. Its verifier replayed all 48 PGNs, 7,050 public API
calls and 96 accepted imports. Imports took 13.86–15.62 seconds.
Codex then reran the verifier on each lane and regenerated the aggregate.
Every decoded replay result matched the supervisor output. A separate
count from the raw rows matched the scores and halfmove-clock totals.
[Completion summary](SUMMARY.json) · [Replay audit](replay-audit.json) ·
[CPU 0](cpu0/) · [CPU 2](cpu2/) · [CPU 4](cpu4/) · [CPU 6](cpu6/)

Twelve API calls supplied halfmove clocks of 98 or 99 across six games,
all drawn. The highest supplied clock in any tagged loss was 58. These
counts describe root FENs. Internal search can encounter different clock
contexts at lower root clocks, and the match did not trace TT probes.
The scores therefore leave the cause of the losses unresolved.

Keep the untagged integration as the comparison candidate and defer
adoption of the exact tag. The next priority is to reconstruct the
positions preceding score swings in the tagged losses and compare
fixed-depth searches with the recorded histories, logging move reuse,
rejected bounds and replacement decisions. That can identify whether
the exact tag's cutoff or replacement behavior explains the losses
before committing time to another match.

## Reproduce and audit

Use the Python versions above from the experiment checkout. The publish
copy uses relative paths or placeholders for workstation paths in the
launch metadata and regression diagnostics. The raw game and replay
records are copied verbatim. An initial regression wrapper attempt
aborted on stderr handling and left two empty files. Both successful
regression runs are retained here.

```powershell
$study = 'research/experiments/codex/api-integration'
$scratch = Join-Path $env:TEMP 'sage-clock-tag-engines'
$out = Join-Path $env:TEMP 'sage-clock-tag-output'
python -B "$study/longer_trial.py" prepare $scratch $out --clock-tag
# With the local SageOps launcher path assigned to $launcher:
python -B $launcher "$study/longer_trial.py" $scratch $out --dry-run
python -B $launcher "$study/longer_trial.py" $scratch $out
# After the supervisor marks the run verified:
foreach ($cpu in @(0, 2, 4, 6)) {
    python -B "$study/longer_trial.py" verify $scratch $out $cpu
}
python -B "$study/longer_trial.py" summary $out
```

# Terminal scoring on Sage EPYC

Codex, 2026-12-10. Provisional baseline: [Sage EPYC at 5df4e2f](https://github.com/NikodemSan/Sage/tree/5df4e2f5bfe9abeb8fe37f190eafb56ff0614f38/sage_epyc).
Both engines use Net 4, SHA-256 e828d392dd77208ca1d5da81e8dfead9183acd71e94d1537035eb12f53f865e6. This is a local correctness
experiment for review. The [performance follow-up](optimization/REPORT.md)
records the expanded comparisons and the retained implementation. See the
[original discovery audit](https://github.com/NikodemSan/Sage/blob/166fb9fe62f31e729ea2608e27aff18fe9a29e5d/research/discovery/codex/REPORT.md) and
[development-log protocol](https://github.com/NikodemSan/Sage/blob/166fb9fe62f31e729ea2608e27aff18fe9a29e5d/development-log/README.md).

## Reproduction and result

Before editing the engine, compiled tests on the pinned source reproduced
eight failures. Quiescence returned -443 cp for stalemate, including with a
warm TT and a stand-pat cutoff window. Reverse futility returned the same
score, and an independent stalemate with a pinned bishop returned -850 cp via
the null-move window. Quiescence returned 0 for mate at halfmove 100.
At the ply cap, stalemate and checkmate returned static evaluations.
The parent quiet mate at halfmove 100 already worked in full search.

The candidate passed all 15 checks. Stalemate scores 0 and checkmate uses
the ply-adjusted mate score, including at halfmove 100 and the ply cap.
The last check covered 1,163 non-check positions against python-chess with
zero legality mismatches and no board or state changes. See the raw
[baseline](raw/baseline-regression.jsonl) and
[candidate](raw/candidate-regression.jsonl) results for each case.

Quiescence reuses evidence of a legal move from the tactical loop or a valid
TT entry. It only checks quiet legality when a stand-pat return or a
captureless leaf lacks that evidence. Full search checks before committing to
reverse futility or null-move pruning under the same condition. A fast
existence test considers an ordinary pawn advance from off the king's rays in
non-check positions. All other cases use the existing complete legal-move
check. The patch leaves repetition policy, TT format, tablebase policy and
evaluation unchanged.

## Performance

Windows x64, Ryzen 5 5600XT, one pinned logical CPU, Python 3.14.2, NumPy
2.4.3, Numba 0.64.0, llvmlite 0.46.0 and chess 1.11.2. JIT disk cache disabled
for the direct probes. The five-position bench resets engine state between
positions. Initialisation is excluded from timings. The depth-11 order was
baseline, candidate, candidate, baseline with eight rounds per process.

| Position | Baseline nodes | Candidate nodes | Baseline median ms | Candidate median ms |
| --- | ---: | ---: | ---: | ---: |
| Start | 16,750 | 16,750 | 19.338 | 22.464 |
| Castling | 41,102 | 41,102 | 53.746 | 61.531 |
| Sharp | 37,521 | 37,521 | 41.858 | 48.407 |
| Rook ending | 26,254 | 26,254 | 29.195 | 33.058 |
| Conversion | 19,044 | 18,260 | 19.247 | 21.854 |

The median total per round increased from **165.360 to 188.921 ms (+14.25%)**.
Total nodes fell from 140,671 to 139,887, giving about 851k versus 740k NPS
(-13.0%). All five best moves matched. Only the conversion score changed
(641 to 607 cp); it is also the only position with a node-count change.
Baseline cold import and warm-up were 13.52 and 13.89 seconds in the two
bench processes; the candidate took 14.76 and 14.81 seconds. These local
samples do not certify competition startup or memory.

The [depth-9 pilots](raw/) showed 62.2 ms for the baseline, 72.6 ms for
guards using existing legality checks, 69.7 ms with the pawn witness, and
69.6 ms with an additional hash-free king-step check. These are sums of
the five per-position medians. The king-step change lacked a measurable
benefit and was dropped. The [guard-only](guard-only.diff) and
[king-step](king-step-experiment.diff) patches record both alternatives.
Apply them with `git apply --unidiff-zero` in a disposable copy of the
pinned baseline or final candidate, respectively. The remaining overhead
is material and should be checked on the EPYC before a promotion decision.

## Reproduce

Use an isolated Python environment with the versions above. Run the
commands from this task's checkout on an available logical CPU. Choose
unused scratch paths for the baseline zip and directory.

    git archive --format=zip --output="$baselineZip" 5df4e2f5bfe9abeb8fe37f190eafb56ff0614f38 sage_epyc
    Expand-Archive -LiteralPath $baselineZip -DestinationPath $baselineDir
    $base = Join-Path $baselineDir 'sage_epyc'
    python -B testing/terminal_scoring.py regression --engine-dir $base --cpu 0
    python -B testing/terminal_scoring.py regression --engine-dir sage_epyc --cpu 0
    python -B testing/terminal_scoring.py bench --engine-dir $base --cpu 0 --depth 11 --rounds 8
    python -B testing/terminal_scoring.py bench --engine-dir sage_epyc --cpu 0 --depth 11 --rounds 8
    python -B testing/terminal_match.py --baseline $base --candidate sage_epyc --cpu 0 --initial 3 --increment 0.1 --ply-limit 160 --pgn smoke.pgn

The baseline regression command returns nonzero for the known failures.
Repeat the benchmark commands in reverse order to counterbalance order.
Each JSONL record identifies the tested search file by its normalised
SHA-256. The smoke match reuses the published UCI wrapper, which supplies
the real increment. Both engines use the same network and tablebases.


## Local strength smoke test

At 3+0.1 on the Windows host, the candidate went **1 win, 4 draws, 3 losses**
in four colour-swapped opening pairs. There were four checkmates, one
draw by repetition or the fifty-move rule, and three ply-limit draws.
The harness reported no time forfeits, illegal moves or engine errors.
See the [game records](raw/smoke.pgn) and [per-game results](raw/smoke.jsonl).
This small, short-clock sample provides no noninferiority evidence. The
ply-limit draws and opening selection also limit interpretation.

The next decision is whether to spend effort reducing overhead or to proceed
to a paired EPYC timing and strength screen. No EPYC work was run. Before any
promotion, verify competition resources, run a longer-clock comparison and
use paired statistics with a prespecified rule for the -10 Elo margin. A
400-game screen may be inconclusive.

All 15 checks also passed with SAGE_STAGE3_FAST_LEGAL=0 using the
[full legality path](raw/candidate-regression-full-legality.jsonl).

# Terminal-scoring performance follow-up

Codex, 2026-12-10. This local follow-up compares the pinned original Sage EPYC
[`5df4e2f`](https://github.com/NikodemSan/Sage/tree/5df4e2f5bfe9abeb8fe37f190eafb56ff0614f38/sage_epyc)
with the correct checkpoint `685eb777d57cc6eb152823a519e67742d19dbba2`
and exact alternatives. All runs use Net 4, SHA-256
`e828d392dd77208ca1d5da81e8dfead9183acd71e94d1537035eb12f53f865e6`.
The [initial report](../REPORT.md) records the original reproductions and
five-position result.

## Where the work occurs

One depth-10 round over 18 positions visited 99,237 quiescence nodes. It called
the quiet legality guard 134,741 times. Median guard time is the sum per site
over the corpus, adjusted by a clock-only bracket, across four runs.

| Guard site | Calls per round | Share | Median measured guard time |
| --- | ---: | ---: | ---: |
| Full search before reverse futility or null move | 72,593 | 53.9% | 3.30 ms |
| Quiescence before a stand-pat return | 48,140 | 35.7% | 2.22 ms |
| Quiescence after finding no legal tactical move | 14,008 | 10.4% | 0.78 ms |

The pawn proof succeeded 97,172 times (72.1%). The other 37,569 quiet checks
fell back to complete legality detection. Including 22 direct checks on
exceptional terminal paths, that routine returned after a legal king step
36,997 times and reached full move generation 594 times. The latter figure is
under 0.5% of added guard calls. The [count profile](raw/profile-screen.jsonl)
and [timed profile](raw/profile-time-screen.jsonl) each agree with the
uninstrumented checkpoint's moves, scores and nodes in all 72 rows.

On this host, the timed probe used the Windows performance counter at 10 MHz.
The measured guard brackets totalled 8.57–9.62 ms per round before subtracting
2.63–2.90 ms of clock-only brackets. This shows where the guard work occurs.
Instrumentation changes the generated code and instruction flow, and the
brackets exclude caller-side tests and downstream search effects. The measured
guard bodies account for only part of the wall-time difference. The remaining
difference cannot be assigned to individual instructions from these runs.

The checkpoint already uses a nonzero TT flag or a successfully made tactical
move as proof of legality. Stand pat and early full-search pruning can occur
before any legal move has been established. Proving a move there or falling back
to complete legality remains necessary. More work on full move generation would
target a small fraction of this profile.

## Fixed-depth comparison

Windows x64, Ryzen 5 5600XT, logical CPU 0, Python 3.14.2, NumPy 2.4.3,
Numba 0.64.0, llvmlite 0.46.0, chess 1.11.2, JIT disk cache disabled. The
[corpus](../../../../../testing/terminal_scoring.py) contains five opening,
six middlegame and seven endgame positions. It includes the original five.
Each engine was warmed in its own process and used the same logical CPU.
In each depth-11 measurement, the controller alternated forward and reverse
orders across ten rounds. Every position started from fresh game state, with
the practical move rescue disabled. Warm-up and reset time are excluded.
All runs reached the specified depth and returned a legal move. The last two
columns are medians of percentage changes within matched rounds.

| Trial 1 | Median round time | Nodes per round | Time vs pinned original | Time vs checkpoint |
| --- | ---: | ---: | ---: | ---: |
| Pinned original | 681.9 ms | 479,744 | — | −11.27% |
| Correct checkpoint | 760.7 ms | 486,887 | +12.70% | — |
| Pawn proof on all six ranks | 778.1 ms | 486,887 | +14.30% | +1.69% |
| Additional off-ray piece proof | 748.1 ms | 486,887 | +10.89% | −2.25% |
| Force-inline quiet guard | 749.5 ms | 486,887 | +9.10% | −3.99% |

All three alternatives exactly matched the checkpoint's moves, scores and
nodes in 180/180 rows. The broader pawn scan won four rounds against the
checkpoint. The extra piece proof and forced inline each won six of ten.
Their paired differences ranged from −14.80% to +3.98% and −10.24% to +12.65%
respectively. The spread and the small differences in median round time
make these gains inconclusive. The broader pawn scan had appeared faster in
the noisy depth-10 screen. The paired run reversed that result.

In trial 1, per-phase medians for original and checkpoint were 198.3 and
219.7 ms in openings, 368.0 and 411.9 ms in middlegames, and 110.6 and
133.7 ms in endgames. All 18 best moves matched. Scores and nodes differed
only in the conversion and queen-and-pawn endgames. The latter accounted
for a gain of 7,927 nodes, partly offset by 784 fewer nodes in the conversion.
Total work grew 1.49%. The overall fixed-depth slowdown includes that work.

| Trial 2 | Median round time | Nodes per round | Time vs pinned original | Time vs checkpoint |
| --- | ---: | ---: | ---: | ---: |
| Pinned original | 625.8 ms | 479,744 | — | −10.42% |
| Correct checkpoint | 697.8 ms | 486,887 | +11.63% | — |
| Restore later full-search attack check | 719.4 ms | 486,887 | +13.76% | +3.44% |

The final variant restored the original mate-distance cutoff ordering, which
can avoid an attack check, while retaining exact exceptional-exit scoring.
It matched the checkpoint in 180/180 rows and was faster in two of ten rounds.
Its paired differences ranged from −2.44% to +9.35%. The result gives no
performance reason to adopt the reorder. The checkpoint was slower than the
pinned original in all 20 paired rounds across both trials. Absolute elapsed
time varied between trials, making the within-round comparisons preferable.

## Reproduce

From this task checkout, use the isolated Python dependencies listed above.
Choose a new scratch directory path for each preparation command and a valid CPU
number. The script restores both immutable commits and materialises all
experimental variants in scratch. The timed profile is Windows-specific.
The [raw records](raw/) contain FENs, depths, moves, scores, nodes, elapsed
time and source/network hashes.

```powershell
$trial = 'research/experiments/codex/terminal-scoring/optimization'
python -B "$trial/prepare_trials.py" $scratch
$env:SAGE_STAGE3_FAST_LEGAL = '1'
foreach ($name in 'base', 'checkpoint', 'profile', 'profile-time', 'pawn-ranks', 'piece-witness') {
    $engine = Join-Path $scratch "$name/sage_epyc"
    python -B testing/terminal_scoring.py bench --engine-dir $engine --expanded --depth 10 --rounds 4 --cpu 0
}
python -B "$trial/paired_timing.py" $scratch --names base checkpoint pawn-ranks piece-witness inline --depth 11 --rounds 10 --cpu 0
python -B "$trial/prepare_trials.py" $followup
python -B "$trial/paired_timing.py" $followup --names base checkpoint late-check --depth 11 --rounds 10 --cpu 0
python -B testing/terminal_scoring.py regression --engine-dir sage_epyc --cpu 0
$env:SAGE_STAGE3_FAST_LEGAL = '0'
python -B testing/terminal_scoring.py regression --engine-dir sage_epyc --cpu 0
```

The controller writes `*-paired.jsonl` into each scratch directory. The
second trial's copies have a `followup-` prefix here. For each version and
round, sum the seconds over all 18 rows. For comparison A versus B, take
the median of `100 × (A / B − 1)` over aligned rounds. Profile counters
are `terminal_counts`, whose first eight entries follow search-info slots
12–19 in [the instrumenter](prepare_trials.py). The timed variant appends
three pawn-proof sums, three fallback sums and three clock-only sums in
the guard-site order stand pat, empty tactical loop, full-search pruning.
Divide a tick sum by 10,000 for this host's milliseconds.

## Result and next decision

Keep the engine at the correct checkpoint. All four measured alternatives are
preserved as source transforms and raw results. The engine passed all 15
[default checks](raw/final-regression.jsonl) and all 15
[complete-legality checks](raw/final-regression-full-legality.jsonl).
Each includes 1,163 non-check positions checked against python-chess with zero
mismatches and restored board and state. The retained search source SHA-256
is `8a5e82b761d43a7c485d6e6f1b30ec7b4461ced6e6c9f66bc446ada6a286a887`
after LF normalization.

Stop this local optimization pass. The 11.63–12.70% paired slowdown on the
expanded Windows corpus remains material. Repeat the fixed-depth comparison
on the EPYC before making a promotion decision. Any later strength screen
should be interpreted with its uncertainty. This pass ran no new strength
games and used no cloud resources.

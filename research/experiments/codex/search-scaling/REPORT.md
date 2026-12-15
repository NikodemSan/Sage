# Net 4 search scaling on saved middlegame losses

Codex, 2026-12-11. **Prioritise search selectivity on forcing lines at
Net 4.** Raising the depth from 12 to 18 improved Net 4's move on eleven
of 21 saved loss positions, including seven of twelve previously labelled
quiet evaluation errors. Four large misses remained. Net 5-A helped at
depth 12 and had mixed effects against Net 4 at depth 18. A root trace
isolated one large disagreement to a line Sage could find with the same
Net 4 weights and depth when the move was searched in isolation.

## Engineering priority

1. **Search scaling has the strongest immediate diagnostic signal.** The
   [original loss analysis](../../../../analysis/losses_report.md) linked much of the gap
   to evaluation and showed that extra time recovered some mistakes. The
   later [Net 5 report](https://github.com/NikodemSan/Sage/blob/1718bd3e7233e1e9eb5f25dffdef54ca2924baf1/NET5_RESULTS.md)
   found no clear head-to-head gain for Net 5-A and a bigger gap versus
   v9 as clocks lengthened. The useful next test is to locate the first
   divergent reply below the candidate moves identified here. Pin the
   search work and measure recovery of sound moves alongside cost. This
   evidence can feed Claude's planned pruning audit.
2. **Treat new nets and clock allocation as separate comparisons.** Claude
   plans competition-clock EPYC validation of Net 5-A and time-management
   work. The wider net's effects here depend on depth and position. The
   saved positions identify useful probes for that validation. Published
   endgame scaling improved offline scores and finished effectively level
   in its 600-game endgame trial. [Claude handoff](../../claude/REPORT.md)
3. **Retain the correctness work as a separate track.** The untagged
   integration scored 24.5/48 in its fresh-opening replication. The exact
   TT tag scored 20.5/48 against that integration and the pre-fade cache
   increased runtime by 5.20% against the tag. The terminal-scoring fix
   corrected real errors with a measured search cost. These findings give
   stronger reasons to preserve the evidence than to prioritise another
   TT or terminal-scoring match for playing strength. [Integration replication](https://github.com/NikodemSan/Sage/blob/c1584204e0a2458d06637b530ef568bbd869bbb8/research/experiments/codex/api-integration/replication/REPORT.md) ·
   [TT match and runtime](https://github.com/NikodemSan/Sage/blob/2c963bd65bc792d65ea4ccca8676f7abf8c79527/research/experiments/codex/api-integration/tt-static-cache/RUNTIME.md) ·
   [Terminal-scoring timing](https://github.com/NikodemSan/Sage/blob/12b143725a8b1acacd49faffd251a9a90bae7a26/research/experiments/codex/terminal-scoring/optimization/REPORT.md)

## Fixed-depth probes

The suite includes all 21 Net 4 decisive mistakes in the published
middlegame loss corpus with an older Stockfish pre-score above −100 and
at most +250 cp, a loss of at least 100 cp, and either a quiet-drift or
tactical label. It also includes ten seeded controls, five per side,
from ten separate drawn or won Net 4 games. These came from the existing
replay sample at indices 20 and above, with both queens present and
historical after-move scores within ±50 cp. Each case comes from a
different game. The [plan](raw/plan.json) pins source, networks, corpus
hashes and settings. The [cases](raw/cases.json) record exact FENs.

Both nets ran the same unchanged Sage EPYC source `5df4e2f`. Sage searched
each FEN with a cold TT to depth 18. The depth-12 choice comes from the
same iterative search. The original match histories and time use are
outside this replay. Both nets reached depth 18 on all 31 boards.
Median node totals from D12 to D18 rose from 57,576 to 634,672 for Net 4
and from 57,424 to 533,088 for Net 5-A. This tests depth and move choice
and leaves equal-clock performance to its own comparison.

Stockfish 18 ran single-threaded with 64 MiB hash. It searched each root
unrestricted at D22, then scored the union of its best move, the historical
choices and all four Sage choices with restricted-root MultiPV at D20 and
D22. Hash was cleared before each search. Improvement and harm require a
gap of at least 30 cp in the same direction at both oracle depths. A large
miss is a gap of at least 100 cp to the best scored candidate at both.
These are finite-depth, candidate-set comparisons on an error-enriched
sample. They give examples and paired signals and cannot establish Elo.

| Comparison | Better | Worse | Small | Oracle-depth sensitive |
| --- | ---: | ---: | ---: | ---: |
| Net 4 D12 → Net 4 D18 | 11 | 0 | 19 | 1 |
| Net 5-A D12 → Net 5-A D18 | 6 | 1 | 24 | 0 |
| Net 4 → Net 5-A at D12 | 7 | 2 | 22 | 0 |
| Net 4 → Net 5-A at D18 | 2 | 4 | 25 | 0 |

Net 4's large-miss count fell from 11 to 4. Net 5-A had eight at D12 and
five at D18. All ten controls had small changes in every comparison.
For game 247 both nets switched from `g3g4` to `a6a7` with depth, a
327/427 cp recovery at the two oracle depths. For game 52 both nets
chose `e7c5` at D18, a 189/194 cp gap to `a8e8`. Net 5-A had already
chosen `a8e8` at D12. These examples make a one-way explanation based on
evaluation quality or depth alone inadequate.

## Why the better move was missed

Sage searched the actual and preferred moves individually at D18 on the
four large remaining Net 4 misses, with game 247 as a repaired control.
The instrumented unrestricted mode reproduced each original iteration.
Net 4's separate searches ranked Stockfish's move higher in two cases
and lower in two. The gaps for games 86 and 291 remained even when the
better candidate was guaranteed a full-window root search. Those cases
need examination below the root. [Restricted-root records](raw/forced-plan.json)

Game 283 is the clearest root-ranking failure. Stockfish scored `Rxe5`
at 0 and `Rd1` at −247 cp in restricted D22. Net 4 scored them 0 and
−179 cp respectively in independent D18 searches, yet its unrestricted
D18 chose `Rd1`. In the decisive aspiration pass it searched `Rxe5` as
move 45, with child depth 15 and a null window. The result −178 failed
to clear alpha at −175 and the move received no deeper search. Net 5-A
also initially failed low, then re-searched `Rxe5` at full depth and with
a wider window on a later aspiration pass, eventually scoring it 0.
[Net 4 trace](raw/trace-net4.json) · [Net 5-A trace](raw/trace-net5a.json)

Three interventions on this single root gave `Rxe5` one more ply, removed
its root reduction, or entered the full-window stage at D18. Each chose
another move that Stockfish rated at least 221 cp worse at both oracle
depths. In the third intervention the depth-17 child returned
−176 with alpha at −175, even though searching `Rxe5` from the start as
the sole move scored it 0. The trace identifies the fail-low that kept the
move out. The interventions leave the ordering, previous iterations,
windows and subtree state as interacting explanations. They provide no
basis for a blanket reduction change. A high-value next diagnostic is to
trace the first divergent reply after `Rxe5` in the ordinary and isolated
searches and verify the mechanism on games 86, 291 and neutral controls.
[Intervention scoring](raw/trace-intervention-stockfish.json)

The [reply-trace follow-up](REPLY-TRACE.md) completed this investigation on
the four persistent misses and the repaired control.

## Reproduce

Run from the repository root. The fixed-depth and Stockfish phases used
six single-threaded workers on Ryzen 5 5600XT physical cores. The raw
worker headers give Python, NumPy, Numba and python-chess versions.
Use the official [Stockfish 18 Windows AVX2 release](https://github.com/official-stockfish/Stockfish/releases/tag/sf_18).
The ZIP SHA-256 is `6f6c272ebd6ea594377715235c8a7326f75940ef4f4f856f45106028fe6ae900`.
The extracted executable's SHA-256 is in the plan. Choose new paths for
each scratch directory and output.

```powershell
$study = 'research/experiments/codex/search-scaling'
python -B "$study/probe.py" prepare $scratch $out $stockfish
python -B "$study/probe.py" run $scratch $out $stockfish
python -B "$study/force_root.py" $scratch $forcedScratch $out
python -B "$study/trace_root.py" $scratch $traceScratch $out
python -B "$study/trace_root.py" $scratch $interventionScratch $out --intervene --stockfish $stockfish
python -B "$study/summarize.py" $out
```
